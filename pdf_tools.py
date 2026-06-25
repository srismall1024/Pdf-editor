# pdf_tools.py
from PyPDF2 import PdfMerger, PdfReader, PdfWriter
import os

def merge_pdfs(pdf_list, output_file):
    """
    Merge a list of PDFs into output_file.
    Returns (True, message) on success or (False, error_message) on failure.
    """
    merger = PdfMerger()
    try:
        for p in pdf_list:
            merger.append(p)
        with open(output_file, "wb") as f:
            merger.write(f)
        merger.close()
        return True, f"Merged {len(pdf_list)} files -> {output_file}"
    except Exception as e:
        return False, f"Merge failed: {e}"

def split_pdf(input_pdf, output_prefix, pages_per_file):
    """
    Split input_pdf into multiple files, each with pages_per_file pages.
    output files will be named like output_prefix_part1.pdf
    """
    try:
        reader = PdfReader(input_pdf)
        total = len(reader.pages)
        if pages_per_file < 1:
            return False, "pages_per_file must be >= 1"
        part = 1
        for start in range(0, total, pages_per_file):
            writer = PdfWriter()
            for i in range(start, min(start + pages_per_file, total)):
                writer.add_page(reader.pages[i])
            out_name = f"{output_prefix}_part{part}.pdf"
            with open(out_name, "wb") as f:
                writer.write(f)
            part += 1
        return True, f"Split into {part-1} files (prefix: {output_prefix})"
    except Exception as e:
        return False, f"Split failed: {e}"

def extract_text(input_pdf):
    """
    Extract text from each page and return (True, text) or (False, error_message).
    """
    try:
        reader = PdfReader(input_pdf)
        out = []
        for i, page in enumerate(reader.pages, start=1):
            text = page.extract_text()
            out.append(f"----- Page {i} -----\n{text or ''}\n")
        return True, "\n".join(out)
    except Exception as e:
        return False, f"Extract failed: {e}"

def extract_pages(input_pdf, page_indices, output_file):
    """
    Extract specified pages (0-based indices) to output_file.
    """
    try:
        reader = PdfReader(input_pdf)
        writer = PdfWriter()
        for idx in page_indices:
            writer.add_page(reader.pages[idx])
        with open(output_file, "wb") as f:
            writer.write(f)
        return True, f"Extracted pages -> {output_file}"
    except Exception as e:
        return False, f"Extract pages failed: {e}"

def add_watermark(input_pdf, watermark_pdf, output_file):
    """
    Merge watermark (first page) onto every page of input_pdf.
    """
    try:
        reader = PdfReader(input_pdf)
        watermark = PdfReader(watermark_pdf)
        wm_page = watermark.pages[0]
        writer = PdfWriter()
        for p in reader.pages:
            p.merge_page(wm_page)
            writer.add_page(p)
        with open(output_file, "wb") as f:
            writer.write(f)
        return True, f"Watermark applied -> {output_file}"
    except Exception as e:
        return False, f"Watermark failed: {e}"
