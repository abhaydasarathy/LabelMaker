# ✉️ Address Label Maker

A modular, production-ready application for parsing addresses and generating printable, highly-customizable PDF address label sheets. Built to run as both a **modern Web UI** (Flask-based SPA) and a **native Desktop UI** (CustomTkinter).

---

### 💖 The Story Behind This Project
This project was born out of a real-world need: creating clean, properly formatted address labels to place on invitation cards for a sister's wedding. After searching the internet and finding no tools that worked reliably, was easy to use, or offered precise custom dimensions, I went ahead and built this!

---

## ✨ Features

- **Double-Interface Design**:
  - **Web Mode (Recommended)**: A modern, responsive single-page web app with a premium dark-themed UI, live interactive layout preview, color pickers, and drag-and-drop file support.
  - **Desktop Mode**: A sleek, platform-native GUI window built using CustomTkinter.
- **Smart Address Parsing**:
  - Automatically parses single-line comma-separated addresses (e.g., `Name, Street, City, ZIP`) and splits them into clean, balanced label lines.
  - Supports multi-line block addresses separated by empty lines.
- **File Imports**: Drag-and-drop or upload Excel (`.xlsx`), CSV, and Text (`.txt`) files to load hundreds of guest addresses instantly.
- **Interactive Live Preview**: See precisely how your text fits onto the physical paper page, complete with live zooming and real-time layout updates as you tweak margins.
- **ReportLab PDF Generation**: Generates standard vector PDFs ensuring crisp text alignment and rounded borders on label grids, perfect for printing on peel-and-stick labels.
- **Avery Presets**: Ready-to-go templates for popular sheet sizes (Avery 5160, L7160, 24-labels, etc.) plus a "Custom" preset to specify your own dimensions down to the millimeter.

---

## 🛠️ Getting Started

### 1. Prerequisites
Make sure you have Python 3.10+ installed. Install the package dependencies using:

```bash
pip install -r requirements.txt
```

*Required libraries include:* `customtkinter`, `reportlab`, `pymupdf` (fitz), `pandas`, `openpyxl`, and `flask`.

### 2. Running the Application

#### A. Run in Web Mode (Recommended)
Boot up the local web server and open the interface in your browser:

```bash
python main.py --web
```
Or manually visit **[http://127.0.0.1:5000](http://127.0.0.1:5000)**.

#### B. Run in Desktop GUI Mode
Run the native desktop application window:

```bash
python main.py
```
*(Note: If a window manager or display is missing in headless/remote environments, the script will automatically fallback to Web Mode).*

---

## 📝 Customization & Styling

You can configure almost every dimension of your label sheet:
- **Paper Configuration**: Letter, A4, or Legal sizing.
- **Grid Layout**: Specify number of rows and columns.
- **Dimensions & Spacing**: Adjust label width/height and vertical/horizontal gaps between them in millimeters.
- **Margins**: Customize top, bottom, left, and right page margins.
- **Typography**: Change font family (Helvetica, Times, Courier), font size, weight (bold), style (italic), alignment, and text color.
- **Borders & Padding**: Customize border thickness, border radius, background color, and inner text padding.

---

## 📋 Included Label Presets

| Preset | Paper Size | Label Width | Label Height | Grid (Cols × Rows) | Best Use Case |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Avery 5160** | Letter | 66.675 mm | 25.400 mm | 3 × 10 | Standard business envelope mailing (US/Canada) |
| **Avery L7160** | A4 | 63.500 mm | 38.100 mm | 3 × 7 | Standard International address labels |
| **24 Labels** | A4 | 63.500 mm | 33.900 mm | 3 × 8 | Standard address labels |
| **16 Labels** | A4 | 99.100 mm | 33.900 mm | 2 × 8 | Wide address / package details |
| **10 Labels** | A4 | 99.100 mm | 57.000 mm | 2 × 5 | Small shipping labels |
| **8 Labels** | A4 | 99.100 mm | 67.700 mm | 2 × 4 | Large shipping / parcel labels |
| **Custom** | - | *Configurable* | *Configurable* | *Configurable* | Custom sheets bought from local stores |

---

## 👨‍💻 Project Structure

```
AddressLabelMaker/
├── AddressLabelMaker/
│   ├── app.py              # Flask Web Backend
│   ├── main.py             # Entrypoint (handles startup modes & fallbacks)
│   ├── ui.py               # CustomTkinter GUI panel layouts
│   ├── parser.py           # Address extraction algorithms & file parses
│   ├── pdf_generator.py    # ReportLab PDF layout & drawing canvas logic
│   ├── preview.py          # PDF-to-image render engine using PyMuPDF
│   ├── settings.py         # Config settings data structures
│   ├── templates.py        # Preset definitions and layout mapping
│   ├── utils.py            # Helper tools for printing & file handling
│   ├── templates/
│   │   └── index.html      # Glassmorphic single-page web app frontend
│   └── requirements.txt    # Python dependencies
└── .gitignore
```

---

## 📜 License
This project is open-source. Feel free to copy, modify, and use it to print labels for your own events, weddings, or shipping needs!