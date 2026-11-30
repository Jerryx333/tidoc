"""Lay out automatically printed inspection PDFs without rasterizing them."""

from pathlib import Path

from pypdf import PdfReader, PdfWriter, Transformation

A4_WIDTH = 595
A4_HEIGHT = 842


def layout_verification_pdf(source: Path, destination: Path) -> None:
    """Fit each visible source page into the upper half of a portrait A4 page."""
    writer = PdfWriter()
    with source.open("rb") as stream:
        reader = PdfReader(stream)
        if reader.metadata and reader.metadata.title:
            writer.add_metadata({"/Title": reader.metadata.title})
        for printed in reader.pages:
            if printed.rotation:
                printed.transfer_rotation_to_content()
            box = printed.cropbox
            width, height = float(box.width), float(box.height)
            scale = min(A4_WIDTH / width, (A4_HEIGHT / 2) / height)
            left = (A4_WIDTH - width * scale) / 2
            bottom = A4_HEIGHT - height * scale
            transform = Transformation().translate(
                -float(box.left), -float(box.bottom)
            ).scale(scale).translate(left, bottom)
            sheet = writer.add_blank_page(A4_WIDTH, A4_HEIGHT)
            sheet.merge_transformed_page(printed, transform)
        if not writer.pages:
            raise ValueError("查验单 PDF 没有页面。")
        writer.write(destination)
