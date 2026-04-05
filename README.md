# 🥥 Capstone 15

## Struktur Repositori

- **`/backend`**: Berisi skrip Python (`gis_engine.py`) untuk geoprocessing (pemotongan batas, perhitungan Elevasi/Slope, masking infrastruktur) dan konfigurasi Docker.
- **`/frontend`**: Berisi *dashboard* UI HTML/JS menggunakan Cesium untuk memvisualisasikan hasil (Layer Vektor & Raster) secara interaktif 3D.
- **`/data`**: Folder penyimpanan spasial.
  - `/raw`: Tempat meletakkan data mentah (misal: file `.tif` DEMNAS).
  - `/processed`: Tempat hasil *generate* otomatis (PNG, TopoJSON) yang akan dibaca oleh Frontend.

---

## Prasyarat (Prerequisites)

1. **[Docker Desktop](https://www.docker.com/products/docker-desktop)**.
2. **[Node.js](https://nodejs.org/)**.
3. Extension **Live Server** di VS Code.

---

## Cara Menjalankan Proyek (Langkah Demi Langkah)

### Langkah 1: Persiapan Konfigurasi Lokal
1. *Clone* repositori ini.
2. Duplikat file `.env.example` yang ada di luar folder (root) dan ubah namanya menjadi **`.env`**.
3. Buka file `.env` tersebut dan masukkan token Cesium Ion milik masing masing (Dapatkan dari [cesium.com/ion](https://ion.cesium.com/)).

### Langkah 2: Menyalakan Mesin Docker (Database & Python)
Buka terminal di dalam folder utama proyek (root), lalu jalankan:
```
docker-compose up -d
```

### Langkah 3: Persiapan Data (Raster & Vektor)
Karena ukuran data spasial sangat besar, data tidak diunggah ke GitHub. Lakukan ini di laptop masing-masing.
Download dan masukkan ke folder folder berikut:

Raster: Masukkan file DEMNAS_xxxx.tif ke dalam folder data/raw/elevasi/. Cari di (https://tanahair.indonesia.go.id/portal-web/unduh/demnas)

Vektor: 
infrastruktur : https://download.geofabrik.de/asia/indonesia/sumatra.html (contoh sumatra nunggu vps). letakkan di dalam folder data/raw/infrastruktur/
hanya pindahkan file yang di namanya ada:
- Roads
- Waterways
- Water_A
- Railways
- Buildings
- Landuse

Batas Wilayah : https://geoservices.big.go.id/portal/home/item.html?id=38f5b7a705b44f959bd25cb99680f78e. buat folder bernama "indonesia.gdb" di dalam data/raw/batas wilayah/. ektrak hasil download dan letakkan isinya di dalam indonesia.gdb

### Langkah 4: Install Mapshaper
Install mapshaper di terminal di lokal masing-masing.
```
npm install -g mapshaper
```

### Langkah 5: Eksekusi Pipeline Geoprocessing
Opsi A: Menggunakan Virtual Environment Lokal (Rekomendasi)

```
cd backend
python -m venv venv
# Aktivasi venv (Windows):
venv\Scripts\activate
# Aktivasi venv (Mac/Linux):
source venv/bin/activate

pip install -r requirements.txt
```

Opsi B: Menggunakan Docker (Jika lokal gagal)
Jika menggunakan Opsi B, ganti awalan perintah python di Langkah 5 & 6 menjadi docker exec -it capstone_python bash -c "python [app]or[scripts]/[nama_file].py".

### Langkah 5: Load Data ke Database
Jalankan skrip ini untuk menyuntikkan data Vektor (Batas Wilayah & Infrastruktur) ke dalam PostGIS:

# Pastikan venv aktif jika pakai Opsi A
python scripts/db_loader.py

### Langkah 6: Eksekusi Pipeline Geoprocessing
Jalankan engine utama untuk memotong lahan dan menghasilkan 8 Layer Kesesuaian Lahan:

python app/gis_engine.py

### Langkah 7: Menampilkan Hasil di Frontend
Buka folder frontend/app/.

Klik kanan pada file index.html dan pilih "Open with Live Server".

