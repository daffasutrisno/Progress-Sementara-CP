import geopandas as gpd
from sqlalchemy import create_engine
import fiona
import glob
import os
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


GDB_PATH = os.path.join(BASE_DIR, "data", "raw", "batas_wilayah", "Indonesia.gdb")
SHP_DIR = os.path.join(BASE_DIR, "data", "raw", "infrastruktur")

def import_batas_wilayah():
    try:
        layers = fiona.listlayers(GDB_PATH)
        layer_target = layers[0] 
        for layer in layers:
            if 'KABKOTA' in layer and 'AR' in layer:
                layer_target = layer
                break
        
        print(f"\n🔍 Membaca layer: {layer_target} (Ini mungkin butuh waktu beberapa detik/menit...)")
        gdf = gpd.read_file(GDB_PATH, layer=layer_target, engine="pyogrio")
        
        # Validasi CRS (Coordinate Reference System)
        if gdf.crs != "EPSG:4326":
            print("🔄 Mengonversi koordinat ke EPSG:4326 (Derajat GPS)...")
            gdf = gdf.to_crs("EPSG:4326")

        print("💾 Menyuntikkan Batas Wilayah ke PostGIS...")
        # Menyimpan ke database sebagai tabel 'batas_kabkota'
        gdf.to_postgis("batas_kabkota", engine, if_exists="replace", index=False)
        print("✅ SUKSES: Tabel 'batas_kabkota' berhasil dibuat!")
        
    except Exception as e:
        print(f"❌ Gagal memproses GDB: {e}")

def import_infrastruktur():
    print("\n⏳ Sedang memindai file SHP Infrastruktur (OSM)...")
    shp_files = glob.glob(os.path.join(SHP_DIR, "*.shp"))
    
    if not shp_files:
        print(f"⚠️ Tidak ada file .shp ditemukan di {SHP_DIR}")
        return

    for shp in shp_files:
        # Nama file akan dijadikan nama tabel (misal: gis_osm_roads_free_1)
        table_name = os.path.basename(shp).replace('.shp', '').lower()
        print(f"\n📍 Membaca layer: {table_name}...")
        
        try:
            # Membaca file SHP menggunakan pyogrio agar lebih cepat
            gdf = gpd.read_file(shp, engine="pyogrio")
            
            # Pengecekan Sistem Koordinat
            if gdf.crs != "EPSG:4326":
                print(f"🔄 Mengonversi koordinat {table_name} ke EPSG:4326...")
                gdf = gdf.to_crs("EPSG:4326")

            print(f"💾 Menyuntikkan {table_name} ke PostGIS (BISA MEMAKAN WAKTU LAMA)...")
            # Replace akan menghapus tabel gagal sebelumnya dan membuat ulang dari nol
            gdf.to_postgis(table_name, engine, if_exists="replace", index=False)
            print(f"✅ SUKSES: {table_name} berhasil dimasukkan!")
            
        except Exception as e:
            print(f"❌ Gagal memproses {table_name}: {e}")

if __name__ == "__main__":
    print("=== MEMULAI MIGRASI DATA SPASIAL ===")
    
    import_batas_wilayah()
    import_infrastruktur() 
    
    print("\n🎉 SEMUA DATA VEKTOR BERHASIL MASUK KE DATABASE!")