# Walkthrough: Sipoting (Sistem Pemilihan KPU LUBER JURDIL)

Aplikasi ini telah selesai dikembangkan dan diverifikasi menggunakan **Django 6.0**, **SQLite**, dan **Vanilla CSS**. Seluruh workflow dari login pemilih, registrasi kehadiran TPS, pembuatan token QR, bilik suara elektronik, rekonsiliasi data, hingga real count dan pengumuman pemenang telah berfungsi dengan sempurna.

### 2. Template Hasil Pemilihan Umum
#### [MODIFY] [results.html](file:///c:/Users/go/sipoting/voting/templates/voting/results.html)
- **Bar Chart Race (Balapan Diagram Batang)**: Merombak tampilan perolehan suara tiap kandidat dari tata letak grid kartu horizontal menjadi diagram batang horizontal bertumpuk secara vertikal (menggunakan kontainer absolut).
- **Skema Warna Unik (Custom Gradient)**: Membedakan warna aksen visual untuk setiap bar kandidat menggunakan siklus warna premium (Indigo, Emerald, Amber, Rose, Blue) agar serasi 100% dengan irisan diagram lingkaran (Pie Chart). Warna unik ini diterapkan pada badge nomor urut, garis luar foto, teks perolehan suara, dan gradasi warna isi diagram batang beserta efek cahayanya (*glow overlay*).
- **Animasi Saling Balap Real-Time**: 
  - Saat simulasi dimulai, urutan kandidat disusun berdasarkan nomor urut default dari atas ke bawah.
  - Seiring suara masuk dihitung satu per satu, posisi `top` masing-masing bar kandidat diubah secara dinamis via JavaScript menggunakan properti CSS `transition` yang halus.
  - Batang kandidat akan meluncur naik/turun melewati satu sama lain secara dinamis (saling balap) sesuai urutan perolehan suara tertinggi secara real-time.
  - Lebar progress bar kandidat dihitung relatif terhadap perolehan suara kandidat utama (pemimpin suara) agar dinamika persaingan terlihat lebih ketat dan dramatis.
- **Penyembunyian Selama Simulasi**: Card Ringkasan Suara (`#summary-card`) disembunyikan sepenuhnya selama proses "balapan" ini berlangsung.
- **Efek Reveal Akhir**: Setelah seluruh suara habis direkonstruksi dan balapan selesai:
  1. Peringkat akhir dikunci.
  2. Card Ringkasan Suara meluncur naik secara dramatis dengan kelas CSS `.slide-up-fade`.
  3. Diagram lingkaran (Pie Chart) memuat data final dengan animasi putar melingkar yang lambat (1.2 detik).
- **Sinkronisasi Trigger Publikasi & Re-play**:
  - Pada saat tombol **Selesai & Publikasikan Hasil Pemilu** diklik oleh panitia (dan dikonfirmasi), server kini otomatis me-generate token unik baru di database (`REPLAY_TRIGGER_TOKENS`) dan mengubah status menjadi `'published'`.
  - Halaman hasil real-time (`results.html`) yang sedang dipantau oleh audiens akan mendeteksi transisi status ini secara instan lewat polling otomatis, menghapus status putar di sessionStorage, dan memicu reload halaman secara serentak untuk menampilkan overlay presentasi hasil secara otomatis bagi semua pemirsa tanpa mengharuskan refresh manual.
  - Skrip pemuatan halaman (`DOM Content Loaded`) akan memeriksa kecocokan token ini untuk memastikan bahwa baik dari **Aksi Publikasi Pertama** (menampilkan modal tombol presentasi) maupun **Aksi Putar Ulang** (langsung auto-start tanpa modal), animasi terpicu secara konsisten dan andal.
  - Ketika pemungutan suara di-reset (`reset_voting_session`), token `REPLAY_TRIGGER_TOKENS` dibersihkan (kembali ke `"0"`) untuk memulai simulasi pemilu baru dengan bersih.
- **Pembersihan Tombol Debug Replay**: Tombol "Putar Ulang Animasi Hasil" telah **dihapus sepenuhnya dari halaman publik results.html** untuk menjaga privasi kontrol. Fitur putar ulang kini hanya dapat dijalankan secara eksklusif oleh panitia melalui tombol "Replay" di dashboard panitia.
- **Penanganan Sesi Re-play**: Jika animasi hasil pemilu telah selesai disaksikan dan tidak ada trigger publikasi/replay baru (token cocok dengan sessionStorage), bar kandidat langsung disusun dalam posisi urutan pemenang akhir dan diagram pie langsung ditampilkan.

### 3. Template Surat Suara Digital (Bilik Suara)
#### [MODIFY] [booth_select_candidate.html](file:///c:/Users/go/sipoting/voting/templates/voting/booth_select_candidate.html)
- **Ekspansi Target Area Klik (Pilih Kandidat)**: Pemilih kini dapat mengklik bagian-bagian tertentu dari surat suara kandidat untuk memicu aksi pemilihan (membuka modal konfirmasi):
  - **Nomor Urut** (badge bulat merah).
  - **Foto/Gambar** kandidat.
  - **Teks Nama Lengkap** kandidat (bertipe `display: block` agar tetap berada di barisnya sendiri).
  - **Teks Nomor Urut** kandidat (bertipe `display: block` agar tidak sebaris dengan nama kandidat).
  - **Tagline Visi** kandidat (deskripsi singkat).
- **Pembatasan Area Statis (Tidak Klik)**: Klik pada area kosong kartu (background putih) dan teks/toggle akordion *"📖 Lihat Visi & Misi Kandidat"* sengaja **tidak dipicu** agar pemilih tidak sengaja memilih saat hanya berniat membuka detail visi/misi lengkap.
- **Efek Hover Visual**: Menambahkan transisi CSS premium (`.booth-clickable`) di mana nomor urut, foto, dan teks yang bisa diklik akan memberikan feedback hover instan (sedikit membesar/glow/berubah warna) untuk memandu pemilih secara intuitif.

### 4. Dashboard Panitia & Real-time Antrean
#### [MODIFY] [views.py](file:///c:/Users/go/sipoting/voting/views.py) & [urls.py](file:///c:/Users/go/sipoting/voting/urls.py)
- **Urutan Status Kehadiran Kustom**: Mengubah pengurutan daftar pemilih pada tab **Registrasi Kehadiran** agar diurutkan berdasarkan beban status (`status_pemilih`) kustom:
  1. **Terdaftar** (registered) - Paling atas untuk memudahkan pencarian/verifikasi warga baru datang.
  2. **Hadir di TPS (Menunggu)** (present).
  3. **Sudah Diberi Token** (token_given).
  4. **Selesai Memilih** (voted) - Di paling bawah karena proses hak pilihnya sudah tuntas.
- Di dalam masing-masing kelompok status tersebut, pemilih tetap diurutkan secara alfabetis berdasarkan nama lengkap (`voter__nama_lengkap`).
- **[NEW] API Antrean Pemilih Hadir (`api_present_voters`)**: Menambahkan endpoint JSON `/api/present-voters/` yang mengembalikan semua pemilih aktif dengan status `'present'` (Hadir di TPS & Mengantre).

#### [MODIFY] [committee_dashboard.html](file:///c:/Users/go/sipoting/voting/templates/voting/committee_dashboard.html)
- **Polling JavaScript Real-Time**: Menambahkan logika polling pada tab **Pembagian Token** yang memanggil `/api/present-voters/` setiap 7 detik. Ketika ada pemilih baru yang melakukan verifikasi wajah atau diregistrasi kehadirannya oleh panitia di tab terpisah, nama mereka akan otomatis ditambahkan ke baris tabel antrean pembagian token secara real-time tanpa perlu refresh halaman.

---

---

## 🔒 Desain Keamanan & Kerahasiaan (LUBER JURDIL)

Untuk mematuhi asas **Rahasia**, sistem **Sipoting** menggunakan struktur database yang didekopling (decoupled):
1. **Pendaftaran & Token**: 
   - Pemilih terdaftar diverifikasi kehadirannya di TPS, lalu dibuatkan model `VoteToken` berisi kode unik (misalnya: `C623F63B`) yang berkaitan dengan `VoterProfile` pemilih tersebut. Ini memastikan satu pemilih hanya mendapatkan satu hak pilih sekali pakai.
2. **Pencatatan Pilihan Anonim**:
   - Ketika pemilih memilih kandidat di bilik suara, pilihan dicatat ke tabel `AnonymousVote` yang hanya memiliki kolom `candidate_id` dan `created_at`.
   - **TIDAK ADA** referensi kunci asing (foreign key) atau data log yang menghubungkan data `Voter` atau `VoteToken` dengan baris `AnonymousVote` yang dibuat.
   - Token ditandai terpakai (`is_used = True`), dan pemilih dide-registrasi (`status_pemilih = 'voted'`). 
   - Hal ini membuat pemetaan suara pemilih secara teknis **mustahil didekripsi** di database SQLite, menjamin pilihan tetap **RAHASIA**.

---

## 📂 Struktur Berkas yang Dibuat & Dimodifikasi

Berikut adalah berkas-berkas utama yang diimplementasikan:
1. **[settings.py](file:///c:/Users/go/sipoting/sipoting/settings.py)**: Mengatur model user kustom (`voting.CustomUser`), zona waktu lokal `Asia/Jakarta`, serta direktori unggahan foto kandidat/pemilih.
2. **[urls.py (Project)](file:///c:/Users/go/sipoting/sipoting/urls.py)** & **[urls.py (App)](file:///c:/Users/go/sipoting/voting/urls.py)**: Menghubungkan seluruh routing URL login, registrasi, dashboard panitia, bilik suara, dan hasil real-count.
3. **[models.py](file:///c:/Users/go/sipoting/voting/models.py)**: Mendefinisikan entitas KPU (`CustomUser`, `CandidateProfile`, `VoterProfile`, `SystemConfig`, `VoteToken`, `AnonymousVote`).
4. **[forms.py](file:///c:/Users/go/sipoting/voting/forms.py)**: Form validasi data profil kandidat, pemilih, serta form pendaftaran oleh panitia yang menguji batasan tanggal pendaftaran aktif.
5. **[views.py](file:///c:/Users/go/sipoting/voting/views.py)**: Berisi logika alur TPS, pembuatan token QR, token gates, pencatatan suara anonim, dan dashboard monitoring panitia. Ditambahkan juga deteksi parameter `is_scanned` untuk secara pintar menentukan apakah pemilih yang tokennya dibagikan lewat scanner langsung di-redirect ke halaman monitoring (lewati halaman print), sementara pemilihan manual tetap diarahkan ke `token_display.html` untuk dicetak.
6. **[style.css](file:///c:/Users/go/sipoting/static/css/style.css)**: Desain antarmuka premium dengan tema warna Navy-Indigo modern, glassmorphic cards, responsif tables, animasi mikro, dan format print layout.
7. **[seed_db.py](file:///c:/Users/go/sipoting/seed_db.py)**: Script seeder untuk mempermudah uji coba dengan membuat user admin, panitia, kandidat, dan pemilih secara otomatis.

---

## 🎨 Pratinjau Tampilan & Alur Antarmuka (Carousel)

Berikut adalah urutan tangkapan layar (screenshots) dari alur uji coba yang sukses dijalankan:

````carousel
![1. Halaman Beranda KPU Sipoting](C:\Users\go\\.gemini\antigravity-ide\brain\3bffb316-a352-4196-ad16-d1efead77772\homepage_load_1782246483500.png)
<!-- slide -->
![2. Formulir Login Terpadu](C:\Users\go\\.gemini\antigravity-ide\brain\3bffb316-a352-4196-ad16-d1efead77772\login_page_1782246492879.png)
<!-- slide -->
![3. Portal Data Diri Pemilih](C:\Users\go\\.gemini\antigravity-ide\brain\3bffb316-a352-4196-ad16-d1efead77772\voter_profile_1782246502854.png)
<!-- slide -->
![4. Dashboard Panitia - Registrasi Hadir](C:\Users\go\\.gemini\antigravity-ide\brain\3bffb316-a352-4196-ad16-d1efead77772\presence_marked_1782246529314.png)
<!-- slide -->
![5. Cetak Kartu Token & QR Code](C:\Users\go\\.gemini\antigravity-ide\brain\3bffb316-a352-4196-ad16-d1efead77772\token_display_1782246541317.png)
<!-- slide -->
![6. Bilik Suara Elektronik - Surat Suara](C:\Users\go\\.gemini\antigravity-ide\brain\3bffb316-a352-4196-ad16-d1efead77772\ballot_page_1782246566319.png)
<!-- slide -->
![7. Konfirmasi Suara LUBERJURDIL](C:\Users\go\\.gemini\antigravity-ide\brain\3bffb316-a352-4196-ad16-d1efead77772\vote_success_1782246582940.png)
<!-- slide -->
![8. Monitoring Real Count Panitia](C:\Users\go\\.gemini\antigravity-ide\brain\3bffb316-a352-4196-ad16-d1efead77772\final_results_1782246618734.png)
````

---

## 🎥 Rekaman Video Uji Coba

Anda dapat melihat rekaman alur pengujian lengkap dari login pemilih, panitia registrasi, pencetakan token, bilik suara, hingga visualisasi hasil pada video berikut:

![Rekaman Jalannya Alur Uji Coba](/C:/Users/go/.gemini/antigravity-ide/brain/3bffb316-a352-4196-ad16-d1efead77772/voting_flow_test_1782246473269.webp)
