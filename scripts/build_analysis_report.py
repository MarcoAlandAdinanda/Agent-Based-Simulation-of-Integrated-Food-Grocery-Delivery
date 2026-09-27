from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = ROOT / "output" / "analysis" / "experiment_20260924T141907_63b13e9e"
FIG = ANALYSIS / "figures"
OUT = ROOT / "reports" / "temuan_hasil_eksperimen_integrasi_food_grocery.docx"


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=110, start=120, bottom=110, end=120):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{margin}"))
        if node is None:
            node = OxmlElement(f"w:{margin}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def keep_with_next(paragraph):
    paragraph.paragraph_format.keep_with_next = True


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    fld_char1 = OxmlElement("w:fldChar")
    fld_char1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_char2 = OxmlElement("w:fldChar")
    fld_char2.set(qn("w:fldCharType"), "end")
    run._r.extend([fld_char1, instr, fld_char2])


def add_caption(doc, text):
    p = doc.add_paragraph(style="Caption")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(text)
    p.paragraph_format.keep_with_next = True
    return p


def add_figure(doc, filename, caption, width=6.25):
    add_caption(doc, caption)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(8)
    shape = p.add_run().add_picture(str(FIG / filename), width=Inches(width))
    shape._inline.docPr.set("descr", caption)
    shape._inline.docPr.set("title", caption)
    return p


def add_note(doc, lead, text):
    p = doc.add_paragraph()
    r = p.add_run(lead)
    r.bold = True
    p.add_run(text)
    return p


def add_bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    p.add_run(text)
    return p


def add_table(doc, headers, rows, widths=None, font_size=9):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.style = "Table Grid"
    hdr = table.rows[0]
    set_repeat_table_header(hdr)
    for i, header in enumerate(headers):
        cell = hdr.cells[i]
        cell.text = header
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_shading(cell, "D9E7F5")
        set_cell_margins(cell)
        for p in cell.paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(font_size)
    for row_idx, values in enumerate(rows):
        cells = table.add_row().cells
        for i, value in enumerate(values):
            cells[i].text = str(value)
            cells[i].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cells[i])
            if row_idx % 2:
                set_cell_shading(cells[i], "F5F7FA")
            for p in cells[i].paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.CENTER
                for r in p.runs:
                    r.font.size = Pt(font_size)
    if widths:
        for row in table.rows:
            for i, width in enumerate(widths):
                row.cells[i].width = Cm(width)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return table


def configure_styles(doc):
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Aptos"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Aptos")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Aptos")
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor(0, 0, 0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.12

    title = styles["Title"]
    title.font.name = "Aptos Display"
    title.font.size = Pt(20)
    title.font.bold = True
    title.font.color.rgb = RGBColor(0, 0, 0)
    title.paragraph_format.space_after = Pt(10)
    title_ppr = title.element.get_or_add_pPr()
    borders = title_ppr.find(qn("w:pBdr"))
    if borders is not None:
        title_ppr.remove(borders)

    for name, size, before, after in (
        ("Heading 1", 15, 14, 7),
        ("Heading 2", 12.5, 11, 5),
        ("Heading 3", 11, 8, 4),
    ):
        style = styles[name]
        style.font.name = "Aptos Display"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True

    caption = styles["Caption"]
    caption.font.name = "Aptos"
    caption.font.size = Pt(9)
    caption.font.italic = False
    caption.font.color.rgb = RGBColor(55, 65, 81)
    caption.paragraph_format.space_before = Pt(6)
    caption.paragraph_format.space_after = Pt(4)


def build():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    configure_styles(doc)
    for section in doc.sections:
        section.top_margin = Cm(2.2)
        section.bottom_margin = Cm(2.0)
        section.left_margin = Cm(2.5)
        section.right_margin = Cm(2.5)
        section.header_distance = Cm(1.0)
        section.footer_distance = Cm(1.0)
        add_page_number(section.footer.paragraphs[0])

    p = doc.add_paragraph(style="Title")
    p.add_run("Temuan Hasil Eksperimen Integrasi Layanan Food dan Grocery Delivery")
    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.LEFT
    meta.paragraph_format.space_after = Pt(14)
    meta.add_run("30 replikasi  |  6 kondisi  |  180 model runs\n").bold = True
    meta.add_run("Perbandingan utama  integrasi p = 0,44 terhadap food only baseline")

    doc.add_heading("Ringkasan Temuan", level=1)
    doc.add_paragraph(
        "Integrasi pada probabilitas 0,44 meningkatkan produktivitas dan hasil ekonomi, tetapi "
        "menurunkan tingkat layanan food. Produktivitas naik 0,0935 service unit per driver hour, "
        "atau sekitar 14,7 persen dari mean baseline. Pada saat yang sama, food completion rate "
        "turun 11,66 percentage points dan P90 waktu penyelesaian food bertambah 34,18 ticks."
    )
    add_bullet(doc, "Pendapatan platform per order meningkat sekitar Rp1.297.")
    add_bullet(doc, "Profit pengemudi meningkat sekitar Rp2.813 per order dan Rp70.316 per driver.")
    add_bullet(doc, "Intensitas emisi turun 207,7 unit per service unit, tetapi total emisi naik sekitar 0,71 persen.")
    add_bullet(doc, "Integrated order memiliki completion rate 48,29 persen dan cancellation rate 48,00 persen.")
    doc.add_paragraph(
        "Hasil ini menunjukkan bahwa produktivitas tidak cukup sebagai satu-satunya dasar keputusan. "
        "Kebijakan integrasi memerlukan batas minimum untuk completion rate dan waktu penyelesaian."
    )

    doc.add_heading("Konteks dan Metode Analisis", level=1)
    doc.add_paragraph(
        "Eksperimen membandingkan kondisi integrasi dengan food only baseline. Kondisi referensi "
        "menggunakan probabilitas integrasi 0,44. Setiap kondisi dijalankan pada 30 replikasi, dan "
        "perbandingan menggunakan pasangan replikasi dengan seed yang sama. Efek didefinisikan sebagai "
        "nilai kondisi integrasi dikurangi nilai baseline yang sesuai."
    )
    doc.add_paragraph(
        "Pipeline eksperimen menghitung confidence interval 95 persen dengan 10.000 bootstrap resamples. "
        "Normalitas paired differences diperiksa menggunakan Shapiro Wilk. Paired t test atau Wilcoxon "
        "signed rank dipilih sesuai hasil pemeriksaan, lalu koreksi Holm diterapkan pada lima KPI primer. "
        "Seluruh 360 run, 30 pasangan per kondisi, rentang rate, dan urutan confidence interval lolos "
        "pemeriksaan integritas."
    )
    add_note(doc, "Asumsi utama  ", "Satu komponen food dan satu komponen grocery dihitung sebagai service unit yang setara. Mesin simulasi menetapkan satu tick sebagai satu menit, tetapi hasil tetap ditulis dalam tick agar sesuai dengan keluaran eksperimen.")

    doc.add_page_break()
    doc.add_heading("Parameter dan Alur Eksperimen", level=1)
    doc.add_paragraph(
        "Simulasi merepresentasikan satu hari operasi pada grid 50 kali 50. Permintaan mengikuti profil "
        "food per jam dari dataset eksperimen. Setiap hari menghasilkan 300 pesanan dan dilayani oleh 12 "
        "pengemudi. Model menyediakan 50 restoran dan 15 toko grocery. Horizon simulasi adalah 1.440 ticks, "
        "dengan 60 ticks per jam."
    )

    doc.add_heading("Parameter Dasar Model", level=2)
    add_table(
        doc,
        ["Kelompok", "Parameter", "Nilai", "Penjelasan"],
        [
            ["Ruang dan waktu", "Grid dan horizon", "50 x 50; 1.440 ticks", "Satu tick setara satu menit dalam mesin simulasi"],
            ["Permintaan", "Pesanan harian", "300", "Waktu kedatangan mengikuti profil permintaan food per jam"],
            ["Agen dan merchant", "Pengemudi", "12", "Jumlah armada tetap pada seluruh kondisi"],
            ["Agen dan merchant", "Restoran dan toko", "50; 15", "Posisi dibangkitkan per skenario replikasi"],
            ["Persiapan", "Food", "Normal 12,90; SD 4,01", "Nilai negatif dipotong ke nol dan dibulatkan ke tick penuh"],
            ["Persiapan", "Grocery", "Normal 31; SD 19", "Diperlakukan dengan aturan pembulatan yang sama"],
            ["Pergerakan", "Jarak per langkah", "0,5 km", "Setiap perpindahan grid dihitung sebagai setengah kilometer"],
            ["Biaya dan emisi", "Biaya dan emisi per langkah", "Rp200; 30 g CO2", "Asumsi operasi untuk setiap perpindahan aktual"],
        ],
        [3.0, 4.0, 3.4, 6.5],
        font_size=8.4,
    )
    doc.add_paragraph(
        "Nilai persiapan food merupakan meal ready offset yang dipakai sebagai proksi waktu persiapan, "
        "bukan pengukuran langsung durasi memasak. Parameter biaya, tarif, pembagian pendapatan, dan emisi "
        "merupakan asumsi model yang digunakan secara konsisten pada seluruh kondisi."
    )

    doc.add_page_break()
    doc.add_heading("Rancangan Kondisi Eksperimen", level=2)
    add_table(
        doc,
        ["Komponen rancangan", "Nilai yang diuji", "Fungsi dalam eksperimen"],
        [
            ["Replikasi", "30; seed 42 sampai 71", "Membentuk 30 day blocks yang independen"],
            ["Probabilitas integrasi", "0; 0,22; 0,44; 0,66", "Nilai 0 adalah baseline dan 0,44 adalah kondisi referensi"],
            ["Multiplier persiapan food", "1,00", "Ditetapkan pada nilai referensi"],
            ["Multiplier persiapan grocery", "1,00", "Ditetapkan pada nilai referensi"],
            ["Pemilihan toko", "Uniform; terdekat dari restoran; terdekat dari pelanggan", "Menguji aturan penentuan toko grocery"],
            ["Total kondisi dan run", "6 kondisi; 180 run", "Rancangan one factor at a time dengan 30 replikasi"],
        ],
        [4.3, 5.4, 7.2],
        font_size=8.6,
    )
    doc.add_paragraph(
        "Setiap kondisi integrasi dibandingkan dengan baseline p = 0 pada replikasi yang memakai seed dan "
        "skenario permintaan yang sama. Untuk perubahan multiplier persiapan food, baseline pembanding memakai "
        "multiplier food yang sama. Cara ini mempertahankan paired comparison ketika faktor tersebut berubah."
    )

    doc.add_heading("Alur Pelaksanaan Eksperimen", level=2)
    flow_steps = [
        "Untuk setiap replikasi, pipeline membangkitkan satu skenario harian dari seed yang telah ditetapkan. Skenario berisi jadwal permintaan, calon karakteristik pesanan, posisi awal pengemudi dan merchant, serta urutan aktivasi pengemudi.",
        "Skenario harian yang sama dijalankan kembali pada seluruh kondisi. Dengan demikian, perubahan hasil antarkondisi berasal dari parameter perlakuan, bukan dari perbedaan realisasi permintaan atau posisi awal.",
        "Pada pesanan terintegrasi, rute layanan mengikuti urutan toko grocery, restoran, lalu pelanggan. Probabilitas integrasi menentukan bagian pesanan yang mengikuti mekanisme tersebut.",
        "Setelah setiap run selesai, pipeline mencatat output layanan, completion dan cancellation, waktu penyelesaian, pendapatan, profit pengemudi, jarak, serta emisi.",
        "Output kondisi integrasi dikurangi output baseline pasangannya pada setiap replikasi. Paired differences ini menjadi dasar estimasi efek rata rata, confidence interval, uji signifikansi, dan analisis sensitivitas.",
    ]
    for index, step in enumerate(flow_steps, start=1):
        p = doc.add_paragraph(style="List Number")
        p.add_run(step)
    add_note(doc, "Taksonomi KPI  ", "KPI dikelompokkan menurut subjek yang diukur: Customer, Driver, Merchant, Platform, Environment, dan System. Research question memakai KPI lintas-subjek, tetapi bukan kategori KPI. Lima KPI primer tetap merupakan atribut analisis yang terpisah dari subjek.")

    doc.add_page_break()
    doc.add_heading("Temuan Berdasarkan Subjek KPI", level=1)

    doc.add_heading("Driver — Produktivitas Operasional", level=2)
    add_note(doc, "Jawaban  ", "Ya. Produktivitas naik dari 0,6345 menjadi 0,7280 service unit per driver hour.")
    add_table(
        doc,
        ["Indikator", "Baseline", "Integrasi", "Efek", "CI 95 persen", "Cohen dz"],
        [["Service unit per driver hour", "0,6345", "0,7280", "+0,0935", "0,0841 sampai 0,1035", "3,37"]],
        [4.6, 2.1, 2.1, 2.0, 4.0, 1.8],
    )
    add_figure(doc, "paired_productivity.png", "Gambar 1 Perbandingan produktivitas berpasangan pada 30 replikasi", width=6.15)
    doc.add_paragraph(
        "Peningkatan setara dengan sekitar 14,7 persen dari mean baseline. Seluruh 30 pasangan replikasi "
        "menunjukkan arah kenaikan yang sama. Efek signifikan setelah koreksi Holm dan Cohen dz sebesar "
        "3,37 menunjukkan selisih yang besar relatif terhadap variasi paired difference. Hasil ini tetap "
        "perlu dibaca bersama asumsi bahwa layanan food dan grocery memiliki bobot service unit yang sama."
    )

    doc.add_page_break()
    doc.add_heading("Customer — Tingkat Layanan Food", level=2)
    add_note(doc, "Jawaban  ", "Ya. Food completion rate turun dan ekor waktu penyelesaian menjadi lebih panjang.")
    add_table(
        doc,
        ["Indikator", "Baseline", "Integrasi", "Efek", "CI 95 persen"],
        [
            ["Food completion rate", "60,91%", "49,26%", "-11,66 pp", "-12,28 sampai -11,02 pp"],
            ["P90 food completion", "93,00 ticks", "127,18 ticks", "+34,18 ticks", "31,69 sampai 36,72 ticks"],
        ],
        [4.4, 2.5, 2.5, 2.5, 4.2],
    )
    add_figure(doc, "primary_food_service_effects.png", "Gambar 2 Efek integrasi terhadap tingkat layanan food", width=6.2)
    doc.add_paragraph(
        "Kedua indikator menunjukkan penurunan layanan yang material dan signifikan setelah koreksi Holm. "
        "Completion rate turun pada seluruh replikasi, sedangkan P90 completion time meningkat pada seluruh "
        "replikasi. Karena P90 menggambarkan pengalaman pesanan pada ekor distribusi, kenaikan 34,18 ticks "
        "menunjukkan risiko keterlambatan yang tidak terlihat jika evaluasi hanya memakai nilai rata-rata."
    )
    add_figure(doc, "productivity_service_tradeoff.png", "Gambar 3 Hubungan deskriptif antara efek produktivitas dan food completion rate", width=5.7)
    doc.add_paragraph(
        "Pada tingkat replikasi, korelasi antara perubahan produktivitas dan perubahan food completion rate "
        "adalah r = 0,735 dengan p < 0,001. Korelasi ini hanya menggambarkan pola antarefek replikasi dan "
        "tidak menjadi estimasi kausal tambahan."
    )

    doc.add_page_break()
    doc.add_heading("Driver dan Platform — Hasil Finansial", level=2)
    add_note(doc, "Jawaban  ", "Integrasi meningkatkan pendapatan platform dan profit pengemudi dalam simulasi.")
    add_table(
        doc,
        ["Indikator", "Efek rata rata", "CI 95 persen"],
        [
            ["Pendapatan platform per order", "+Rp1.297", "Rp1.198 sampai Rp1.400"],
            ["Profit pengemudi per order", "+Rp2.813", "Rp2.534 sampai Rp3.091"],
            ["Profit pengemudi per driver", "+Rp70.316", "Rp63.526 sampai Rp77.331"],
        ],
        [7.0, 4.0, 6.0],
    )
    add_figure(doc, "economic_effects.png", "Gambar 4 Perubahan hasil ekonomi pada kondisi integrasi referensi", width=6.25)
    doc.add_paragraph(
        "Seluruh confidence interval berada di atas nol. Hasil ekonomi ini berasal dari struktur biaya dan "
        "pendapatan dalam model. Angka tersebut belum mencakup validasi eksternal terhadap respons permintaan, "
        "biaya implementasi, atau perubahan perilaku pelanggan."
    )

    doc.add_heading("Environment — Dampak Emisi", level=2)
    add_note(doc, "Jawaban  ", "Efisiensi emisi membaik, tetapi emisi total tidak turun.")
    add_table(
        doc,
        ["Indikator", "Perubahan", "CI 95 persen"],
        [
            ["Intensitas emisi per service unit", "-207,7 unit", "-231,4 sampai -184,2"],
            ["Service output", "+14,80%", "13,16% sampai 16,43%"],
            ["Total emisi", "+0,71%", "0,03% sampai 1,38%"],
        ],
        [7.0, 4.0, 6.0],
    )
    add_figure(doc, "output_emission_tradeoff.png", "Gambar 5 Perubahan output layanan dan total emisi", width=5.65)
    doc.add_paragraph(
        "Output layanan naik jauh lebih cepat daripada total emisi, sehingga intensitas emisi menurun. "
        "Namun, kenaikan total emisi sebesar 0,71 persen berarti hasil ini tidak dapat dinyatakan sebagai "
        "penurunan emisi absolut. Marginal emission per additional service unit juga memiliki confidence "
        "interval yang melintasi nol, sehingga besar efek marginalnya belum pasti."
    )

    doc.add_page_break()
    doc.add_heading("Customer — Pengalaman Integrated Order", level=2)
    add_note(doc, "Jawaban  ", "Kinerja integrated order masih lemah karena completion rate hampir sama dengan cancellation rate.")
    add_table(
        doc,
        ["Indikator", "Mean", "CI 95 persen"],
        [
            ["Integrated completion rate", "48,29%", "46,87% sampai 49,71%"],
            ["Integrated cancellation rate", "48,00%", "46,52% sampai 49,41%"],
            ["Integrated unfinished rate", "3,71%", "3,16% sampai 4,30%"],
            ["Mean completion time", "107,86 ticks", "106,22 sampai 109,55"],
            ["P90 completion time", "143,96 ticks", "140,85 sampai 147,13"],
            ["P90 grocery pickup wait", "30,50 ticks", "28,89 sampai 32,17"],
        ],
        [7.2, 3.5, 6.0],
    )
    add_figure(doc, "integrated_order_outcomes.png", "Gambar 6 Hasil integrated order pada probabilitas integrasi 0,44", width=6.0)
    doc.add_paragraph(
        "Hanya sekitar separuh integrated order yang selesai, sementara hampir separuh dibatalkan. "
        "Food pickup wait tercatat nol dalam keluaran model, sedangkan mean grocery pickup wait sebesar "
        "10,51 ticks dan P90 sebesar 30,50 ticks. Perbedaan ini perlu diperiksa bersama logika proses model "
        "sebelum diterjemahkan menjadi rekomendasi operasional terperinci."
    )

    doc.add_page_break()
    doc.add_heading("Pertanyaan 5 Apakah Kesimpulan Bertahan pada Skenario Sensitivitas", level=2)
    add_note(doc, "Jawaban  ", "Trade off utama tetap muncul, tetapi besar efek berubah secara sistematis pada probabilitas integrasi dan aturan pemilihan toko.")
    doc.add_paragraph(
        "Nilai pada analisis sensitivitas adalah perubahan efek integrasi relatif terhadap kondisi referensi "
        "p = 0,44. Confidence interval yang melintasi nol menunjukkan bahwa perbedaan dari kondisi referensi "
        "belum jelas pada tingkat 95 persen."
    )
    add_bullet(doc, "Probabilitas 0,22 mengurangi keuntungan produktivitas, tetapi memperkecil penurunan food completion rate dan kenaikan P90 completion time.")
    add_bullet(doc, "Probabilitas 0,66 menambah keuntungan produktivitas dan pendapatan, tetapi kembali memperburuk completion rate dan P90 completion time.")
    add_bullet(doc, "Pemilihan toko terdekat dari restoran memberi perbaikan terbesar pada lima KPI relatif terhadap aturan uniform dalam kondisi referensi.")
    doc.add_page_break()
    add_figure(doc, "sensitivity_primary_metrics.png", "Gambar 7 Perubahan efek lima KPI primer pada skenario sensitivitas", width=4.55)
    doc.add_paragraph(
        "Skenario preparation multiplier bersifat eksploratif dan belum dikalibrasi secara empiris. "
        "Karena itu, hasil sensitivitas lebih tepat digunakan untuk mengenali arah dan titik pengungkit "
        "model daripada memprediksi besarnya perubahan di operasi nyata."
    )

    doc.add_page_break()
    doc.add_heading("Sintesis Jawaban Penelitian", level=1)
    doc.add_paragraph(
        "Integrasi food dan grocery delivery pada probabilitas 0,44 meningkatkan produktivitas, pendapatan "
        "platform, profit pengemudi, dan efisiensi emisi per unit layanan. Manfaat tersebut disertai penurunan "
        "material pada food completion rate dan kenaikan waktu penyelesaian. Pengalaman integrated order juga "
        "belum memadai karena tingkat pembatalannya hampir sama dengan tingkat penyelesaian."
    )
    doc.add_paragraph(
        "Analisis sensitivitas memperlihatkan bahwa peningkatan probabilitas integrasi memperbesar manfaat "
        "produktif sekaligus memperburuk perlindungan layanan food. Waktu persiapan grocery dan aturan pemilihan "
        "toko menjadi pengungkit penting. Dalam model ini, pemilihan toko terdekat dari restoran memberi "
        "kombinasi hasil terbaik relatif terhadap kondisi referensi."
    )
    doc.add_paragraph(
        "Keputusan penerapan sebaiknya menetapkan guardrail untuk food completion rate, P90 completion time, "
        "dan cancellation rate sebelum mengoptimalkan produktivitas. Hasil ekonomi dan intensitas emisi tidak "
        "cukup untuk menyimpulkan bahwa integrasi telah meningkatkan kinerja sistem secara keseluruhan."
    )

    doc.add_heading("Keterbatasan Interpretasi", level=1)
    add_bullet(doc, "Service unit food dan grocery dianggap setara dan tidak diberi bobot berdasarkan beban kerja atau nilai layanan.")
    add_bullet(doc, "Mesin simulasi mendefinisikan satu tick sebagai satu menit, tetapi hubungan satuan model ini dengan durasi operasi nyata belum dikalibrasi secara eksternal.")
    add_bullet(doc, "Skenario preparation multiplier merupakan uji eksploratif, bukan parameter yang telah dikalibrasi dari data lapangan.")
    add_bullet(doc, "Pendapatan, profit, dan emisi merupakan keluaran model dan belum divalidasi terhadap perilaku permintaan serta biaya implementasi nyata.")
    add_bullet(doc, "Tiga puluh replikasi mendukung perbandingan internal, tetapi tidak menjamin validitas eksternal pada wilayah atau pola permintaan lain.")

    doc.add_heading("Lampiran Hasil KPI Primer", level=1)
    add_table(
        doc,
        ["KPI", "Baseline", "Integrasi", "Efek dan CI 95 persen", "Holm", "Cohen dz"],
        [
            ["Service unit per driver hour", "0,6345", "0,7280", "+0,0935  [0,0841; 0,1035]", "Signifikan", "3,37"],
            ["Food completion rate", "0,6091", "0,4926", "-0,1166  [-0,1228; -0,1102]", "Signifikan", "-6,59"],
            ["P90 food completion", "93,00", "127,18", "+34,18  [31,69; 36,72]", "Signifikan", "4,74"],
            ["Platform revenue per order", "Rp5.854", "Rp7.151", "+Rp1.297  [Rp1.198; Rp1.400]", "Signifikan", "4,49"],
            ["Emission intensity", "1.702,9", "1.495,2", "-207,7  [-231,4; -184,2]", "Signifikan", "-3,11"],
        ],
        [4.7, 2.2, 2.2, 4.6, 2.2, 2.1],
        font_size=8.2,
    )
    doc.add_paragraph(
        "Catatan  Efek dihitung sebagai integrasi dikurangi baseline. Nilai positif tidak selalu menguntungkan. "
        "Pada completion time dan emisi, nilai yang lebih rendah lebih baik. Setiap estimasi menggunakan 30 pasangan replikasi."
    )

    doc.core_properties.title = "Temuan Hasil Eksperimen Integrasi Layanan Food dan Grocery Delivery"
    doc.core_properties.subject = "Laporan hasil analisis eksperimen"
    doc.core_properties.author = ""
    doc.core_properties.keywords = "agent based simulation, food delivery, grocery delivery, experiment"
    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build()
