import geopandas as gpd
from sqlalchemy import create_engine
import rasterio
from rasterio.merge import merge
from rasterio.mask import mask
from rasterio.features import shapes
from shapely.geometry import box, shape
import numpy as np
import pandas as pd
import os
import glob
import subprocess
from dotenv import load_dotenv
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(os.path.join(BASE_DIR, '.env'))

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5433")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "rahasia")
DB_NAME = os.getenv("DB_NAME", "kelapa_db")

DB_URL = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(DB_URL)


ELEVASI_DIR = os.path.join(BASE_DIR, "data", "raw", "elevasi")
PROCESSED_DIR = os.path.join(BASE_DIR, "data", "processed")

def get_batas_kota(nama_kota):
    print(f"\n1. Narik Batas Wilayah dari database '{nama_kota.upper()}'...")
    query = f"""SELECT * FROM batas_kabkota WHERE LOWER("NAMOBJ") LIKE LOWER('%%{nama_kota}%%') LIMIT 1"""
    gdf_batas = gpd.read_postgis(query, engine, geom_col='geometry')
    gdf_batas.set_crs("EPSG:4326", inplace=True)
    return gdf_batas

def bangun_ultimate_mask(gdf_batas):
    print("2. Menyatukan Raw TIF M& Membangun MASK (Irisan Batas Wilayah dan TIF)")
    tif_files = glob.glob(os.path.join(ELEVASI_DIR, "*.tif"))
    if not tif_files: raise FileNotFoundError("⚠️ KOSONG: Tidak ada file .tif!")

    file_sources = [rasterio.open(tif) for tif in tif_files]
    mosaic, out_trans = merge(file_sources)
    
    h, w = mosaic.shape[1], mosaic.shape[2]
    west, south = rasterio.transform.xy(out_trans, h, 0)
    east, north = rasterio.transform.xy(out_trans, 0, w)
    gdf_dem_bounds = gpd.GeoDataFrame(geometry=[box(west, south, east, north)], crs="EPSG:4326")
    
    ultimate_mask = gpd.overlay(gdf_batas, gdf_dem_bounds, how='intersection')
    
    temp_path = os.path.join(PROCESSED_DIR, "temp_merged.tif")
    out_meta = file_sources[0].meta.copy()
    out_meta.update({"driver": "GTiff", "height": h, "width": w, "transform": out_trans})
    with rasterio.open(temp_path, "w", **out_meta) as dest: dest.write(mosaic)
    
    for src in file_sources: src.close()
    return temp_path, ultimate_mask

def polygonize_and_export(mask_array, transform, out_name):

    print(f"Mengubah Raster menjadi Vektor: {out_name}...")
    hasil_ekstrak = shapes(mask_array, mask=(mask_array == 1), transform=transform)
    geometri_list = [shape(geom) for geom, value in hasil_ekstrak]
    
    if geometri_list:
        gdf = gpd.GeoDataFrame(geometry=geometri_list, crs="EPSG:4326")
        
        print("dissolve jadi poligon.")
        gdf = gdf.dissolve() 
        
        temp_file = os.path.join(PROCESSED_DIR, f"temp_{out_name}.geojson")
        final_file = os.path.join(PROCESSED_DIR, f"{out_name}.topojson")
        
        gdf.to_file(temp_file, driver="GeoJSON")
        subprocess.run(["mapshaper", temp_file, "-simplify", "keep-shapes", "15%", "-o", final_file, "format=topojson"], check=True, shell=True, stdout=subprocess.DEVNULL)
        os.remove(temp_file)

def proses_raster_ke_vektor_terpisah(merged_tif_path, ultimate_mask, nama_kota):
    print("\n3. Memproses Layer Elevasi & Slope menjadi vektor")
    geometri_mask = [feature["geometry"] for feature in ultimate_mask.__geo_interface__["features"]]
    
    with rasterio.open(merged_tif_path) as src:
        out_image, out_transform = mask(src, geometri_mask, crop=True)
        elev_array = out_image[0]
        
        # Hitung Slope
        dx, dy = abs(out_transform[0]) * 111120, abs(out_transform[4]) * 111120
        y_grad, x_grad = np.gradient(elev_array, dy, dx)
        slope_deg = np.degrees(np.arctan(np.sqrt(x_grad**2 + y_grad**2)))

        # LAYER 1: ELEVASI (Misal: 0 - 400 MDPL yang valid)
        print("   -> Ekstraksi Layer Elevasi (0-400m)...")
        elev_mask = np.zeros_like(elev_array, dtype=np.uint8)
        elev_mask[(elev_array > 0) & (elev_array <= 400)] = 1
        polygonize_and_export(elev_mask, out_transform, f"layer_elevasi_{nama_kota.lower()}")

        # LAYER 2: SLOPE (Misal: 0 - 10 derajat yang valid)
        print("   -> Ekstraksi Layer Slope (0-10 derajat)...")
        slope_mask = np.zeros_like(elev_array, dtype=np.uint8)
        slope_mask[(elev_array > 0) & (slope_deg <= 10)] = 1
        polygonize_and_export(slope_mask, out_transform, f"layer_slope_{nama_kota.lower()}")
        
    os.remove(merged_tif_path)

def proses_vektor_infrastruktur(ultimate_mask, nama_kota):
    print("\n 4. Clip layer infrastruktur agar mengikuti mask")
    infra_tables = {
        "gis_osm_roads_free_1": "roads",
        "gis_osm_railways_free_1": "railways",
        "gis_osm_waterways_free_1": "waterways",
        "gis_osm_buildings_a_free_1": "buildings",
        "gis_osm_water_a_free_1": "water",
        "gis_osm_landuse_a_free_1": "landuse"
    }

    for table, nama_layer in infra_tables.items():
        print(f"   -> Memproses {nama_layer.upper()}...")
        query = f"""
            SELECT a.geometry FROM {table} a
            JOIN batas_kabkota b ON ST_Intersects(a.geometry, b.geometry)
            WHERE LOWER(b."NAMOBJ") LIKE LOWER('%%{nama_kota}%%')
        """
        try:
            gdf_infra = gpd.read_postgis(query, engine, geom_col='geometry')
            if not gdf_infra.empty:
                gdf_infra.set_crs("EPSG:4326", inplace=True)
                
                gdf_infra_clipped = gdf_infra.clip(ultimate_mask)
                
                if not gdf_infra_clipped.empty:
                    temp_geojson = os.path.join(PROCESSED_DIR, f"temp_{nama_layer}.geojson")
                    final_topojson = os.path.join(PROCESSED_DIR, f"layer_{nama_layer}_clipped_{nama_kota.lower()}.topojson")
                    
                    gdf_infra_clipped.to_file(temp_geojson, driver="GeoJSON")
                    subprocess.run(["mapshaper", temp_geojson, "-simplify", "keep-shapes", "15%", "-o", final_topojson, "format=topojson"], check=True, shell=True, stdout=subprocess.DEVNULL)
                    os.remove(temp_geojson)
        except Exception: pass

if __name__ == "__main__":
    kota_target = "Bengkalis" 
    try:
        gdf_batas = get_batas_kota(kota_target)
        temp_merged_tif, ultimate_mask = bangun_ultimate_mask(gdf_batas)
        
        proses_raster_ke_vektor_terpisah(temp_merged_tif, ultimate_mask, kota_target)
        proses_vektor_infrastruktur(ultimate_mask, kota_target)
        
        print(f"\n8 Layer selesai🎉\n")
    except Exception as error: print(f"\nError: {error}")