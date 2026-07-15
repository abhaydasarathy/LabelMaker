import os
import io
import base64
import tempfile
from flask import Flask, request, jsonify, send_file, render_template

from parser import Address, parse_text, parse_file
from pdf_generator import generate_pdf, generate_preview_pdf
from preview import pdf_to_images
from settings import LabelSettings
from templates import list_templates, apply_template

app = Flask(__name__)

# Ensure templates directory exists
os.makedirs(os.path.join(os.path.dirname(__file__), "templates"), exist_ok=True)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/templates", methods=["GET"])
def get_templates():
    try:
        templates = list_templates()
        return jsonify({"success": True, "templates": templates})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/template/<name>", methods=["GET"])
def get_template_details(name):
    try:
        settings = LabelSettings()
        updated_settings = apply_template(settings, name)
        return jsonify({"success": True, "settings": updated_settings.to_dict()})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/parse", methods=["POST"])
def api_parse_text():
    try:
        data = request.json or {}
        raw_text = data.get("text", "")
        parsed_addresses = parse_text(raw_text)
        # Format for JSON response
        result = [addr.lines for addr in parsed_addresses]
        return jsonify({"success": True, "addresses": result})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/import", methods=["POST"])
def api_import_file():
    try:
        if "file" not in request.files:
            return jsonify({"success": False, "error": "No file uploaded"}), 400
        
        file = request.files["file"]
        if file.filename == "":
            return jsonify({"success": False, "error": "No file selected"}), 400

        # Save to a temporary file
        suffix = os.path.splitext(file.filename)[1].lower()
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            file.save(tmp.name)
            tmp_path = tmp.name

        try:
            parsed_addresses = parse_file(tmp_path)
            result = [addr.lines for addr in parsed_addresses]
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

        return jsonify({"success": True, "addresses": result})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


def _build_settings_and_addresses(payload):
    settings_dict = payload.get("settings", {})
    addresses_raw = payload.get("addresses", [])
    
    # Convert settings dict to LabelSettings
    settings = LabelSettings.from_dict(settings_dict)
    
    # Convert raw address line lists to Address objects
    addresses = [Address(lines) for lines in addresses_raw if lines]
    
    return settings, addresses


@app.route("/api/preview", methods=["POST"])
def api_preview():
    try:
        data = request.json or {}
        settings, addresses = _build_settings_and_addresses(data)
        
        if not addresses:
            return jsonify({"success": True, "pages": []})

        # Create temporary path for preview PDF
        fd, pdf_path = tempfile.mkstemp(suffix=".pdf", prefix="alm_web_preview_")
        os.close(fd)

        try:
            # Generate preview PDF (max 3 pages for speed)
            generate_preview_pdf(addresses, settings, pdf_path, max_pages=3)
            
            # Convert PDF pages to PIL Images
            zoom = float(settings.zoom) / 100.0 if hasattr(settings, 'zoom') else 1.0
            images = pdf_to_images(pdf_path, zoom=zoom, max_pages=3)
            
            # Convert images to base64 data URLs
            base64_pages = []
            for img in images:
                buffer = io.BytesIO()
                img.save(buffer, format="PNG")
                img_b64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
                base64_pages.append(f"data:image/png;base64,{img_b64}")
                
        finally:
            if os.path.exists(pdf_path):
                os.remove(pdf_path)

        return jsonify({"success": True, "pages": base64_pages})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/export", methods=["POST"])
def api_export():
    try:
        data = request.json or {}
        settings, addresses = _build_settings_and_addresses(data)

        if not addresses:
            return jsonify({"success": False, "error": "No addresses provided"}), 400

        # Create temporary path for exported PDF
        fd, pdf_path = tempfile.mkstemp(suffix=".pdf", prefix="alm_web_export_")
        os.close(fd)

        # Generate the PDF file
        generate_pdf(addresses, settings, pdf_path)

        # Send file back and clean up
        return send_file(
            pdf_path,
            as_attachment=True,
            download_name="address_labels.pdf",
            mimetype="application/pdf"
        )
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
