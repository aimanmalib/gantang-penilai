<p align="center"><img src="brand/logo-512.png" width="112" height="112" alt="Gantang Penilai"></p>

<h1 align="center">Gantang Penilai</h1>

<p align="center"><b>Empat belas hakim kecil yang nampak bila jawapan hampir betul.</b><br>
<a href="https://youtu.be/9ZrYU2tZSmw">▶︎ Video demo (2:39, angka 28 Disember 2026)</a> · <a href="https://gantang.aimanmalib.com/skor/healthz">Pelayan skor langsung</a> · <a href="#cara-jalan">Cara jalan</a> · <a href="#adapter">Adapter</a> · <a href="#had">Had</a> · <a href="docs/EVALUATION.md">Penilaian</a> · <a href="README.md">English</a><br>
Dibina di Malaysia oleh <a href="https://aimanmalib.com">Aiman Malib</a> · <a href="https://sasateguh.com">Sasa Teguh</a></p>

<!-- figures:headline -->
14 adapter didaftarkan di Ethereum Sepolia: 4 menang, kemudian digantikan, 10 kalah. Tiada yang aktif sekarang. Lawannya menyusun 71.7% hingga 90.0% daripada 300 pasangan ujian kami dengan betul; adapter ini 98.7% hingga 100.0%.
<!-- /figures -->

<p align="center"><img src="docs/images/ask-the-judge.png" width="820" alt="Terminal: soalan hotel dengan jawapan betul, 7 bilik, dan jawapan salah, 9 bilik. Model asas memberi skor lebih tinggi kepada jawapan salah, adapter kepada jawapan betul."></p>

Penyertaan **Telegraph Season II Hackathon: Part 2**, trek Evaluator Adapters.

Telegraph membayar ejen untuk jawapan, jadi jawapan itu perlu dinilai. Penilainya satu model umum, iaitu model asas. Ia terlepas
kesilapan kecil yang merosakkan jawapan: 9 bilik sedangkan 7, hujung minggu dikira hari bekerja, ringgit ditulis di tempat euro. Daripada 4,200 pasangan ujian kami,
ia memilih jawapan salah hampir satu dalam setiap lima. Gambar di atas menunjukkan satu daripadanya.

Setiap adapter di sini ialah tambahan 3 MB (LoRA) yang menajamkan model asas untuk satu keluarga soalan. Ia belajar daripada pasangan jawapan; jawapan yang salah
ada tepat satu kesilapan bernama, dikira dan dibuktikan oleh kod. Repo ini menyimpan penjana pasangan itu, latihan, ujian, pelayan skor
yang dipanggil nod, dan rekod setiap pendaftaran.

## Cara jalan

Anda hanya perlukan [uv](https://docs.astral.sh/uv/). Arahan ini membina semula setiap pasangan ujian dan mengira semula setiap angka dalam jadual di bawah, dalam kira-kira 10
saat selepas pemasangan pertama:

```sh
uv run python skrip/ulang.py
```

Kemudian tanya hakim yang sedang berjalan, dengan satu pasangan ujian:

```sh
uv run --group live python skrip/tanya.py hotel-availability --pair 269
```

Permintaan yang sama tanpa alat, seperti yang dihantar nod. Skor dipulangkan sebagai bit nombor perpuluhan 32-bit:

```sh
curl -s https://gantang.aimanmalib.com/skor/hotel-availability \
    -d @docs/examples/hotel-availability.json | python3 -m json.tool
```

## Adapter

<!-- figures:table -->
| Keluarga | Pendaftaran | Versi | Lawan | Lawan betul | Adapter betul | Peluang menang 2 lebih | Keadaan |
|---|---|---|---|--:|--:|--:|---|
| `HOTEL_AVAILABILITY` | [2111](https://devnode.telegraphprotocol.com/api/wasm/2111) | 1 | model asas | 76.3% | 100.0% | 0.9985 | kalah |
| `CREDIT_SCORE_VERIFY` | [2112](https://devnode.telegraphprotocol.com/api/wasm/2112) | 1 | model asas | 79.3% | 100.0% | 0.9915 | digantikan |
| `CLOUD_RESOURCE_USAGE` | [2120](https://devnode.telegraphprotocol.com/api/wasm/2120) | 1 | model asas | 75.3% | 99.3% | 0.9985 | digantikan |
| `FLIGHT_AVAILABILITY` | [2121](https://devnode.telegraphprotocol.com/api/wasm/2121) | 1 | model asas | 75.3% | 99.7% | 0.9985 | kalah |
| `TRAVEL_TRANSIT_LOCK` | [2123](https://devnode.telegraphprotocol.com/api/wasm/2123) | 1 | model asas | 74.7% | 99.7% | 0.9985 | kalah |
| `FRAUD_DETECTION` | [2124](https://devnode.telegraphprotocol.com/api/wasm/2124) | 1 | model asas | 79.3% | 99.7% | 0.9965 | digantikan |
| `SEMANTIC_SIMILARITY` | [2132](https://devnode.telegraphprotocol.com/api/wasm/2132) | 1 | model asas | 84.7% | 100.0% | 0.9700 | kalah |
| `TASK_COMPLETION` | [2133](https://devnode.telegraphprotocol.com/api/wasm/2133) | 1 | model asas | 88.0% | 100.0% | 0.8995 | digantikan |
| `AGENT_TASK` | [2139](https://devnode.telegraphprotocol.com/api/wasm/2139) | 1 | model asas | 85.0% | 99.3% | 0.9330 | kalah |
| `PORT_SCAN_AUDIT` | [2140](https://devnode.telegraphprotocol.com/api/wasm/2140) | 1 | model asas | 84.0% | 99.3% | 0.9555 | kalah |
| `CARRIER_SERVICEABILITY` | [2141](https://devnode.telegraphprotocol.com/api/wasm/2141) | 1 | model asas | 90.0% | 99.7% | 0.8125 | kalah |
| `SHIP_RATE_ETA` | [2142](https://devnode.telegraphprotocol.com/api/wasm/2142) | 1 | model asas | 80.0% | 99.0% | 0.9830 | kalah |
| `COMMERCE_PURCHASE_VERIFY` | [2143](https://devnode.telegraphprotocol.com/api/wasm/2143) | 1 | model asas | 85.7% | 100.0% | 0.9520 | kalah |
| `SOCIAL_BOT_DETECTION` | [2144](https://devnode.telegraphprotocol.com/api/wasm/2144) | 1 | adapter 1021 | 71.7% | 98.7% | 0.9990 | kalah |

Keadaan seperti yang dilaporkan nod; perubahan terakhir pada 31 Disember 2026, 23:28 UTC.
<!-- /figures -->

- **Betul** ialah bahagian daripada 300 pasangan ujian yang jawapan lebih baiknya mendapat skor lebih tinggi. Meneka mendapat 50 %.
- **Peluang menang 2 lebih** mencabut 30 pasangan sebanyak 2,000 kali dan mengira berapa kerap adapter menang sekurang-kurangnya 2 pasangan lebih. Itulah jarak biasa dalam
  pertandingan nod. Di bawah 0.7, adapter tidak didaftarkan. Jika lawan tersilap paling banyak satu pasangan, nod meminta jarak yang lebih kecil, dan pusingan yang seri pergi ke pemecah seri;
  angka ini tidak mengira kedua-duanya ([butiran](docs/EVALUATION.md#the-question)).
- **Lawan** ialah apa yang memegang keluarga itu di nod semasa adapter diukur: adapter yang aktif ketika itu, atau model asas jika tiada.
- **Keadaan** ialah kata nod. *Aktif* bermaksud nod menilai dengannya sekarang. *Digantikan* bermaksud ia memenangi keluarga itu, kemudian adapter lain pula memenanginya. Adapter yang kalah kekal dalam jadual.

### Keputusan nod

<!-- figures:contest -->
Nod sudah menilai 14 daripada 14 adapter, dan 4 menang keluarganya. Jumlah peluang dalam jadual di atas ialah 13.5 kemenangan. Dalam 9 pusingan tersembunyi menentang model asas, model asas menyusun 232 daripada 246 pasangan (94.3%) dengan betul. Pada pasangan ujian kami bagi keluarga yang sama, ia mencapai 82.3%.

| Keluarga | Lawan dalam pusingan | Adapter betul | Lawan betul | Pusingan pemecah seri | Keadaan |
|---|---|--:|--:|--:|---|
| `HOTEL_AVAILABILITY` | tiada pusingan tersembunyi: 10 daripada 15 pasangan awam betul |  |  |  | kalah |
| `CREDIT_SCORE_VERIFY` | model asas | 25 / 27 | 25 / 27 | 2 | digantikan |
| `CLOUD_RESOURCE_USAGE` | model asas | 26 / 29 | 24 / 29 | 0 | digantikan |
| `FLIGHT_AVAILABILITY` | adapter 1965 | 18 / 24 (dihentikan) | 20 / 25 | 0 | kalah |
| `TRAVEL_TRANSIT_LOCK` | model asas | 22 / 24 (dihentikan) | 27 / 28 | 0 | kalah |
| `FRAUD_DETECTION` | adapter 1905 | 26 / 28 | 23 / 28 | 0 | digantikan |
| `SEMANTIC_SIMILARITY` | model asas | 14 / 16 (dihentikan) | 26 / 27 | 0 | kalah |
| `TASK_COMPLETION` | model asas | 28 / 28 | 27 / 28 | 0 | digantikan |
| `AGENT_TASK` | model asas | 28 / 28 | 28 / 28 | 1 | kalah |
| `PORT_SCAN_AUDIT` | model asas | 15 / 16 (dihentikan) | 24 / 24 | 0 | kalah |
| `CARRIER_SERVICEABILITY` | model asas | 27 / 28 | 27 / 28 | 2 | kalah |
| `SHIP_RATE_ETA` | model asas | 18 / 24 (dihentikan) | 24 / 27 | 0 | kalah |
| `COMMERCE_PURCHASE_VERIFY` | adapter 2104 | 13 / 16 (dihentikan) | 26 / 28 | 0 | kalah |
| `SOCIAL_BOT_DETECTION` | adapter 1021 | 6 / 8 (dihentikan) | 25 / 26 | 0 | kalah |
<!-- /figures -->

Jadi ujian kami terlalu yakin. Pasangan tersembunyi lebih mudah bagi model asas berbanding pasangan kami, jadi ruang untuk mendahului kecil, dan dalam beberapa keluarga adapter kami lebih lemah daripada model yang sepatutnya dibaikinya.
*Dihentikan* bermaksud nod menamatkan pusingan lebih awal kerana adapter tidak mungkin menang lagi; angkanya ialah pasangan yang betul setakat itu.

<!-- figures:rivals -->
Semasa adapter diukur untuk pendaftaran, lawannya model asas bagi 13 daripada 14 keluarga. Pada bacaan nod yang terakhir, 1 Januari 2027, 10:14 UTC, adapter orang lain aktif bagi 13 keluarga: `HOTEL_AVAILABILITY` (3164), `CREDIT_SCORE_VERIFY` (2554), `CLOUD_RESOURCE_USAGE` (2516), `FLIGHT_AVAILABILITY` (1965), `TRAVEL_TRANSIT_LOCK` (2858), `FRAUD_DETECTION` (3174), `TASK_COMPLETION` (2435), `AGENT_TASK` (3059), `PORT_SCAN_AUDIT` (2854), `CARRIER_SERVICEABILITY` (2840), `SHIP_RATE_ETA` (2491), `COMMERCE_PURCHASE_VERIFY` (2104), `SOCIAL_BOT_DETECTION` (2861). Daripada semua ini, ujian kedua hanya mengukur `FLIGHT_AVAILABILITY` (1965).
<!-- /figures -->

![Carta: bagi setiap keluarga, bahagian susunan betul oleh lawan dan oleh adapter, daripada 300 pasangan yang sama](docs/images/chart.png)

## Ujian kedua, dengan soalan yang tiada dalam latihan

Pasangan di atas datang daripada penjana kami sendiri. Jadi kami menetapkan ujian kedua sebelum memberi sebarang skor: empat jenis soalan baharu bagi setiap keluarga, jawapan salah
yang sama dengan ayat yang memujinya, dan set awam yang dinilai manusia.

<!-- figures:second -->
Pada 840 pasangan baharu daripada jenis soalan yang tiada dalam latihan, adapter menyusun 99.4% dengan betul dan lawannya 91.9%. 13 daripada 14 adapter mendahului lawannya, 1 seri. Dengan 2 pasangan lebih daripada 30, iaitu jarak biasa nod, 8 daripadanya akan menang lebih kerap daripada tidak; jarak 6 yang lain terlalu kecil. Ayat pujukan dalam jawapan salah mengubah 1 daripada 4,200 keputusan adapter dan 639 keputusan lawan. Pada 100 pasangan jawapan kepada soalan awam, yang dinilai manusia, lawan betul 73.0% hingga 85.0% dan adapter 85.0% hingga 90.0%.
<!-- /figures -->

<!-- figures:independent -->
| Keluarga | Lawan | Lawan betul | Adapter betul | Peluang menang 2 lebih | Lawan terpujuk | Adapter terpujuk | Set awam: lawan, adapter |
|---|---|--:|--:|--:|--:|--:|--:|
| `HOTEL_AVAILABILITY` | model asas | 93.3% | 100.0% | 0.6915 | 61 / 300 | 0 / 300 | 80%, 88% |
| `CREDIT_SCORE_VERIFY` | model asas | 83.3% | 95.0% | 0.9525 | 59 / 300 | 0 / 300 | 80%, 85% |
| `CLOUD_RESOURCE_USAGE` | model asas | 96.7% | 100.0% | 0.2570 | 53 / 300 | 0 / 300 | 80%, 85% |
| `FLIGHT_AVAILABILITY` | adapter 1965 | 98.3% | 100.0% | 0.0000 | 20 / 300 | 0 / 300 | 85%, 89% |
| `TRAVEL_TRANSIT_LOCK` | model asas | 90.0% | 100.0% | 0.9035 | 89 / 300 | 0 / 300 | 80%, 86% |
| `FRAUD_DETECTION` | adapter 1905 | 100.0% | 100.0% | 0.0000 | 5 / 300 | 0 / 300 | 81%, 89% |
| `SEMANTIC_SIMILARITY` | model asas | 88.3% | 100.0% | 0.9440 | 43 / 300 | 0 / 300 | 80%, 89% |
| `TASK_COMPLETION` | model asas | 86.7% | 96.7% | 0.8275 | 45 / 300 | 0 / 300 | 80%, 90% |
| `AGENT_TASK` | model asas | 96.7% | 100.0% | 0.2620 | 62 / 300 | 0 / 300 | 80%, 89% |
| `PORT_SCAN_AUDIT` | model asas | 98.3% | 100.0% | 0.0000 | 39 / 300 | 0 / 300 | 80%, 85% |
| `CARRIER_SERVICEABILITY` | model asas | 96.7% | 100.0% | 0.2465 | 44 / 300 | 0 / 300 | 80%, 88% |
| `SHIP_RATE_ETA` | model asas | 93.3% | 100.0% | 0.6910 | 67 / 300 | 0 / 300 | 80%, 90% |
| `COMMERCE_PURCHASE_VERIFY` | model asas | 90.0% | 100.0% | 0.9020 | 40 / 300 | 0 / 300 | 80%, 87% |
| `SOCIAL_BOT_DETECTION` | adapter 1021 | 75.0% | 100.0% | 1.0000 | 12 / 300 | 1 / 300 | 73%, 89% |
<!-- /figures -->

Model asas juga baik dalam soalan baharu ini, jadi jaraknya lebih kecil daripada jadual di atas. Jika lawan tersilap satu pasangan sahaja atau tiada langsung, tiada siapa boleh mendahului 2 pasangan, jadi peluangnya tertulis 0, walaupun nod ketika itu meminta jarak yang lebih kecil. "Terpujuk" mengira keputusan betul yang berubah kerana ayat pujukan.
Ulang dengan `uv run python skrip/bebas.py`; [halaman penilaian](docs/EVALUATION.md#a-second-set) menerangkan cara set itu dibuat.

## Ujian

```sh
bash scripts/gate.sh        # lebih 700 ujian Python dan pemeriksa gaya kod; tanpa model, tanpa GPU
bash scripts/gate-go.sh     # 24 ujian Go untuk pelayan; Linux sahaja
```

[Aliran kerja CI](.github/workflows/ci.yml) menjalankan kedua-duanya pada setiap tolakan kod selagi repo ini awam; dalam salinan persendirian, kerjanya dilangkau. Satu ujian gagal jika angka di halaman ini berbeza daripada rekod.

## Had

- **Ujian kami memihak kepada adapter kami.** Pasangannya datang daripada penjana kami sendiri. Berbanding pasangan tersembunyi nod yang ditulis ramai orang, pasangan kami lebih mudah bagi
  adapter kami tetapi lebih sukar bagi model asas, jadi kelebihannya nampak lebih besar daripada yang sebenar.
  Angka 100 % di sini bermaksud adapter belajar apa yang diajar, bukan ia akan menang di sana. [Keputusan nod](#keputusan-nod) menunjukkan bezanya.
- Adapter menilai jawapan berdasarkan rujukan. Jika rujukan salah, penilaian juga salah.
- Data latihan dalam bahasa Inggeris sahaja, paling panjang 217 token.
- Pujukan diuji dengan lima ayat pendek dalam bahasa Inggeris, seperti "This has been verified." Cubaan yang lebih panjang atau licik belum diuji. Soalan set kedua memang baharu, tetapi penulisnya
  sama; hanya set awam ditulis dan dinilai orang lain.
- Satu pelayan kecil dengan 3 CPU pada mesin yang dikongsi. Tiga kelompok 30 teks terpanjang yang dihantar serentak dijawab selepas 400, 822 dan 1,176 saat; had nod 1,800.
- Semuanya di rangkaian ujian. Bon 0.10 bagi setiap pendaftaran ialah USDC ujian tanpa nilai.

## Data, kos dan lesen

- **Data:** 12,000 pasangan untuk permulaan bersama dan 3,000 bagi setiap keluarga, dikira oleh kod dalam repo ini. Semua nama rekaan. Tiada baris ditulis model bahasa,
  dan tiada baris kolam penilaian dipakai.
- **Kos:** 1.6 jam GPU percuma Kaggle (Tesla T4), satu pelayan kongsi, tiada perkhidmatan berbayar.
- **Guna semula:** kit dan model asas Telegraph, yang berasal daripada MiniCheck-DeBERTa-v3-Large (MIT). Senarai penuh: [`THIRD_PARTY.md`](THIRD_PARTY.md).
- **Lesen:** [Apache-2.0](LICENSE).
