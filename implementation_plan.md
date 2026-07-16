# Rencana Implementasi: Aplikasi Voting "Sipoting" (LUBERJURDIL)

Aplikasi pemilu/voting berbasis Django dan SQLite yang mengimplementasikan asas **LUBER JURDIL** (Langsung, Umum, Bebas, Rahasia, Jujur, Adil) dengan sistem pembagian peran (roles), manajemen token sekali pakai, dan dashboard panitia.

---

## 🛡️ Penerapan Asas LUBER JURDIL

1. **Langsung & Umum**: Pemilih terdaftar yang telah diverifikasi hadir di TPS dapat langsung memberikan suaranya sendiri.
2. **Bebas**: Pemilih memilih kandidat secara mandiri di bilik suara digital tanpa intervensi.
3. **Rahasia (CRITICAL)**: Database **tidak mencatat** hubungan antara `Voter`/`Token` dengan `Candidate` yang dipilih. 
   - Tabel `AnonymousVote` hanya menyimpan `candidate_id` dan `timestamp` pemilihan.
   - Tabel `Token` dan data `Voter` diperbarui untuk menandai bahwa mereka telah memilih, tetapi tidak ada kunci asing (foreign key) atau referensi silang yang menghubungkan pemilih ke pilihannya.
4. **Jujur & Adil**: 
   - Setiap pemilih hanya memiliki **satu token** sekali pakai dengan batas waktu kedaluwarsa (misalnya 20 menit).
   - Dashboard Panitia memvalidasi integritas data: 
     $$\text{Jumlah Pemilih Hadir} = \text{Token Terpakai} = \text{Total Suara Masuk}$$
   - Hasil suara hanya dapat dilihat setelah panitia secara resmi mempublikasikannya (Publish Results).

---

## 👥 Struktur Peran & Autentikasi

Kami akan menggunakan Custom User Model Django untuk memfasilitasi peran:
1. **Super Admin**: Mengatur konfigurasi global (periode pendaftaran, durasi token) dan mendaftarkan Panitia.
2. **Panitia (Committee)**:
   - Tidak bisa mendaftar sendiri (hanya dibuat oleh Super Admin).
   - Mengelola kehadiran pemilih, pembuatan token, dan publikasi hasil suara.
3. **Pemilih (Voters)**:
   - Dapat mendaftar mandiri atau didaftarkan oleh panitia (selama periode pendaftaran aktif).
   - Melengkapi profil (Username, Email, Nama, Nomor Identitas/NIK, Foto).
4. **Kandidat (Candidates)**:
   - Dapat mendaftar mandiri atau didaftarkan oleh panitia (selama periode pendaftaran aktif).
   - Melengkapi profil (Username, Email, Nama, Nomor Urut, Deskripsi, Visi, Misi, Foto).

---

## 🗄️ Model Data (Database Schema)

### 1. `CustomUser` (Menggantikan model User bawaan Django)
- `role`: CharField (Choices: `admin`, `committee`, `candidate`, `voter`)
- `nama_lengkap`: CharField
- `photo`: ImageField (Default placeholder jika tidak diunggah)

### 2. `CandidateProfile`
- `user`: OneToOneField ke `CustomUser`
- `nomor_urut`: IntegerField (Unik)
- `deskripsi`: TextField
- `visi`: TextField
- `misi`: TextField

### 3. `VoterProfile`
- `user`: OneToOneField ke `CustomUser`
- `nomor_identitas`: CharField (NIK - Unik)
- `status_pemilih`: CharField (Choices: `registered`, `present`, `token_given`, `voted`)
  - `registered`: Baru mendaftar.
  - `present`: Hadir di TPS & sedang mengantre.
  - `token_given`: Sudah menerima token pemilihan.
  - `voted`: Sudah selesai memilih & dide-registrasi.

### 4. `SystemConfig` (Pengaturan Super Admin)
- `candidate_reg_start`: DateTimeField
- `candidate_reg_end`: DateTimeField
- `voter_reg_start`: DateTimeField
- `voter_reg_end`: DateTimeField
- `token_expiry_minutes`: IntegerField (Default: 20)
- `is_published`: BooleanField (Default: False)

### 5. `VoteToken`
- `code`: CharField (Alfanumerik unik 6-8 karakter)
- `voter`: ForeignKey ke `VoterProfile` (Untuk pelacakan status bahwa voter sudah mendapat token, tetapi tidak dihubungkan ke pilihan suara)
- `created_at`: DateTimeField
- `expires_at`: DateTimeField
- `is_used`: BooleanField (Default: False)

### 6. `AnonymousVote` (Data Pilihan Suara - Anonim)
- `candidate`: ForeignKey ke `CandidateProfile`
- `created_at`: DateTimeField (Ditambahkan sedikit delay acak jika diperlukan agar tidak bisa dicocokkan dengan log waktu token dibuat)

---

## 🔄 Alur Pemungutan Suara (Tahap 3)

```mermaid
sequenceDiagram
    autonumber
    actor Pemilih
    actor Panitia Registrasi
    actor Panitia Token
    actor Bilik Suara (Sistem)
    
    Pemilih->>Panitia Registrasi: Tunjukkan Identitas (KTP/NIK)
    Panitia Registrasi->>Panitia Registrasi: Cek NIK di Dashboard & ubah status ke "Present"
    Note over Pemilih: Pemilih menunggu giliran dipanggil
    
    Panitia Token->>Pemilih: Panggil Pemilih
    Panitia Token->>Panitia Token: Generate Token (Batas Waktu e.g. 20 menit)
    Panitia Token->>Pemilih: Berikan Kode Token (Teks + QR Code)
    
    Pemilih->>Bilik Suara (Sistem): Scan/Input Token
    Bilik Suara (Sistem)->>Bilik Suara (Sistem): Validasi Token (Belum terpakai & Belum kedaluwarsa)
    Bilik Suara (Sistem)->>Pemilih: Tampilkan Grid Kandidat (Foto, Nama, No. Urut)
    
    Pemilih->>Bilik Suara (Sistem): Klik Foto & Konfirmasi Pilihan
    Bilik Suara (Sistem)->>Bilik Suara (Sistem): Simpan Suara (Anonim) & Matikan Token (is_used=True)
    Bilik Suara (Sistem)->>Pemilih: Selesai!
    
    Panitia Registrasi->>Pemilih: Celup Tinta / Tandai status Pemilih sebagai "Voted" (De-registrasi)
```

---

## 🎨 Desain Antarmuka & UX

Aplikasi akan menggunakan antarmuka modern dengan **Vanilla CSS** yang responsif, estetis, dan profesional:
- **Tema Warna**: Navy Blue gelap (#0f172a), Indigo modern (#6366f1), dengan aksen Emerald Green (#10b981) untuk indikator sukses.
- **Glassmorphism**: Digunakan pada kartu kandidat dan panel login/booth untuk memberikan kesan premium.
- **Dashboard Panitia (Tabbed Interface)**:
  - **Pendaftaran Kehadiran**: Cari cepat nama/NIK, tombol satu klik untuk menandai kehadiran.
  - **Generator Token**: Generate instan, opsi cetak kartu token dengan QR Code (menggunakan JS Library QR agar instan dan mudah dicetak).
  - **Daftar & Rekonsiliasi**: Memantau grafik kehadiran vs jumlah suara masuk.
- **Bilik Suara Digital (Voting Booth)**: Minimalis, fokus, tombol konfirmasi besar untuk mencegah salah klik.
- **Visualisasi Hasil**: Diagram lingkaran (Chart.js) yang dinamis setelah hasil dipublish.

---

## 🛠️ Langkah Pengembangan

### Fase 1: Setup & Konfigurasi Awal
1. Inisialisasi Django project dan buat aplikasi `voting`.
2. Konfigurasi model `CustomUser`, `CandidateProfile`, `VoterProfile`, `SystemConfig`, `VoteToken`, dan `AnonymousVote`.
3. Jalankan migrasi database SQLite.
4. Buat script pembuat data awal (Super Admin default dan sampel kandidat/pemilih).

### Fase 2: Autentikasi & Registrasi
1. Halaman Login terpadu (mengarahkan user ke dashboard yang sesuai berdasarkan role).
2. Halaman Registrasi Kandidat & Pemilih (dilengkapi validasi rentang tanggal aktif pendaftaran dari `SystemConfig`).
3. Form Panitia untuk mendaftarkan Kandidat/Pemilih secara langsung.

### Fase 3: Dashboard Panitia & Alur Pemungutan Suara
1. Implementasi tab-tab di Dashboard Panitia:
   - **Registrasi**: Cari pemilih, ubah status ke `present`.
   - **Token Giver**: Tampilkan daftar pemilih `present`, generate token, tampilkan QR Code dan tombol cetak.
   - **De-registrasi**: Menampilkan daftar pemilih yang telah selesai memberikan suara.
2. Implementasi Bilik Suara:
   - Form input token.
   - Grid kandidat yang indah.
   - Modal konfirmasi pilihan.
   - Proses pencatatan suara anonim & perubahan status token/pemilih.

### Fase 4: Dashboard Hasil & Publikasi
1. Dashboard hasil untuk Panitia: rekonsiliasi angka pemilih hadir vs suara masuk.
2. Tombol publikasi hasil (Publish) oleh Panitia (memerlukan konfirmasi).
3. Halaman pengumuman hasil publik untuk menampilkan pemenang, total suara, persentase kemenangan, dan grafik interaktif.

### Fase 5: Finetuning Desain & Animasi
1. Penerapan CSS kustom untuk memperindah seluruh tampilan halaman.
2. Penambahan efek hover, transisi halus, dan animasi mikro.
3. Pengujian alur dari awal hingga akhir.

---

## 🧪 Rencana Verifikasi

### Pengujian Manual
1. **Pendaftaran**: 
   - Coba daftar kandidat/pemilih di luar periode tanggal aktif -> Harus ditolak.
   - Panitia mendaftarkan pemilih baru -> Berhasil.
2. **Kerahasiaan (Rahasia)**:
   - Lakukan voting. Periksa database SQLite -> Pastikan tidak ada tabel atau kolom yang dapat memetakan `AnonymousVote` kembali ke `Voter` atau `VoteToken` tertentu.
3. **Integritas Token**:
   - Gunakan token yang sama untuk kedua kalinya -> Harus ditolak.
   - Gunakan token yang sudah melewati batas kedaluwarsa -> Harus ditolak.
4. **Rekonsiliasi**:
   - Cek apakah jumlah suara di dashboard panitia tepat sama dengan jumlah pemilih yang telah selesai memilih.

---

# Rencana Implementasi: Verifikasi Wajah Dua Tahap (Pendaftaran & Verifikasi Biometrik)

Untuk memastikan bahwa wajah yang didaftarkan pada tahap pendaftaran (`voter_reg`) maupun persiapan pemungutan (`preparation`) memang dapat digunakan untuk pengenalan wajah pada saat pemungutan suara, proses perekaman wajah akan diubah menjadi dua langkah wajib:
1. **Pendaftaran Biometrik (Capture)**: Merekam deskriptor wajah awal.
2. **Verifikasi Mandiri (Verify)**: Mencocokkan wajah langsung (live feed) dengan deskriptor yang baru direkam.
Hanya jika verifikasi mandiri ini sukses (jarak Euclidean < 0.55), data biometrik dapat disimpan ke database.

---

## Proposed Changes

### 1. Template Registrasi Pemilih
#### [MODIFY] [committee_register_voter.html](file:///c:/Users/go/sipoting/voting/templates/voting/committee_register_voter.html)
- Ubah alur perekaman wajah menjadi 2 tahap:
  - **Langkah 1**: Tombol "Ambil Biometrik Wajah" diklik untuk menyimpan deskriptor wajah sementara di memory JavaScript.
  - **Langkah 2**: Kamera tetap aktif dan sistem langsung masuk ke mode verifikasi mandiri. Pemilih diminta tetap menghadap kamera untuk mencocokkan wajah live dengan deskriptor sementara tersebut.
  - **Validasi**: Tombol "Simpan Data Pemilih" dinonaktifkan secara default dan hanya aktif apabila proses verifikasi mandiri sukses.

### 2. Template Verifikasi Kehadiran / Pendaftaran Wajah DPT
#### [MODIFY] [committee_verify_presence.html](file:///c:/Users/go/sipoting/voting/templates/voting/committee_verify_presence.html)
- Sesuaikan tampilan antarmuka agar membedakan secara tegas antara **Registrasi/Pendaftaran Wajah** (pada tahap `voter_reg` atau `preparation`) dan **Verifikasi Kehadiran** (pada tahap `voting`):
  - Jika tahap pemilihan **bukan** `voting` (`voter_reg` atau `preparation`):
    - Label tombol submit adalah **"💾 Simpan Registrasi Wajah"**.
    - Tidak ada aksi konfirmasi kehadiran (status pemilih tetap `registered`).
    - Redirect setelah sukses diarahkan ke tab DPT (`/committee/?tab=voters`).
  - Jika tahap pemilihan **adalah** `voting`:
    - Label tombol submit adalah **"💾 Konfirmasi Hadir di TPS"**.
    - Status pemilih diubah menjadi `present` (Hadir).
    - Redirect setelah sukses diarahkan ke tab Kehadiran (`/committee/?tab=presence`).
- Terapkan alur 2 tahap (Pendaftaran Biometrik + Verifikasi Mandiri) ketika melakukan registrasi/pendaftaran wajah baru.

### 3. Logika Backend di Views
#### [MODIFY] [views.py](file:///c:/Users/go/sipoting/voting/views.py)
- Sesuaikan logika redirect pada view `committee_verify_presence` agar jika status pemilihan adalah `voting`, diarahkan ke `/committee/?tab=presence`. Jika di luar tahap `voting` (tahap `voter_reg` atau `preparation`), diarahkan ke `/committee/?tab=voters`.
- Pastikan tidak ada perubahan status menjadi `present` di luar tahap `voting`. Pemilih tetap berstatus `registered`.

---

## Verification Plan

### Manual Verification
1. Buka halaman Pendaftaran Pemilih Baru (`/committee/voter/register/`) pada tahap `voter_reg`.
2. Masukkan identitas pemilih, ambil biometrik, lakukan verifikasi mandiri, dan simpan.
3. Pastikan status pemilih setelah disimpan adalah `Terdaftar` (`registered`), bukan `Hadir` (`present`).
4. Pastikan sistem mengarahkan kembali ke daftar DPT (`?tab=voters`).
5. Pada menu "Verifikasi Wajah" pemilih yang belum memiliki wajah pada tahap `preparation`, pastikan tombol bertuliskan "Simpan Registrasi Wajah" dan setelah selesai diarahkan ke `?tab=voters` dengan status tetap `registered`.
6. Lakukan pengujian di tahap `voting`, pastikan menu tersebut bertuliskan "Konfirmasi Hadir di TPS" dan mengubah status pemilih menjadi `present` (Hadir) serta mengarahkan ke `?tab=presence`.

---

## 💬 Pertanyaan untuk Pengguna (User)
1. **Format Foto**: Apakah foto profil pemilih dan kandidat diunggah secara fisik ke server (disimpan di folder `media/`), atau kita sediakan opsi menggunakan URL gambar / avatar default demi kemudahan demo?
2. **Akses Bilik Suara**: Apakah Bilik Suara (Voting Booth) akan diakses dari komputer khusus (layanan bersama di TPS), sehingga pemilih hanya perlu memasukkan kode token saja tanpa perlu login akun pemilih mereka? *(Sangat direkomendasikan agar pemilih tidak perlu login di bilik suara, cukup input token)*.
