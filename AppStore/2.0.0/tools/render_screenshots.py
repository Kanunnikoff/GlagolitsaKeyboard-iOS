#!/usr/bin/env python3
"""Создаёт локализованные снимки App Store из изображений симуляторов."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[1]
RAW_ROOT = ROOT / "raw"
OUTPUT_ROOT = ROOT / "screenshots"
COPY_PATH = ROOT / "screenshot-copy.json"
MANIFEST_PATH = ROOT / "screenshots-manifest.json"

APP_ICON_PATH = (
    ROOT.parents[1]
    / "GlagolitsaKeyboard"
    / "Assets.xcassets"
    / "AppIcon.appiconset"
    / "Glagolitic.png"
)
MANUSCRIPT_PATH = ROOT / "assets" / "codex-marianus-fol-36r.jpg"
TEXT_FONT_PATH = Path("/System/Library/Fonts/SFNS.ttf")
GLYPH_FONT_PATH = ROOT.parents[1] / "Keyboard" / "Fonts" / "Shafarik-Regular.otf"

TITLE_COLOR = "#FFFFFF"
SUBTITLE_COLOR = "#D8E1FF"
GOLD_COLOR = "#F8C66A"
CYAN_COLOR = "#67E8F9"
BACKGROUND_TOP = (15, 23, 56)
BACKGROUND_BOTTOM = (76, 29, 149)
GLYPHS = "ⰀⰁⰂⰃⰄⰅⰆⰇⰈⰉⰊⰋⰌⰍⰎⰏ"


@dataclass(frozen=True)
class DeviceLayout:
    source_name: str
    output_name: str
    canvas_size: tuple[int, int]
    title_size: int
    subtitle_size: int
    icon_size: int
    title_y: int
    subtitle_gap: int
    keyboard_crop_y: int
    keyboard_blur_height: int
    keyboard_width: int
    keyboard_bottom_margin: int
    alphabet_width: int
    alphabet_y: int
    corner_radius: int


DEVICE_LAYOUTS = (
    DeviceLayout(
        source_name="iphone",
        output_name="iphone-6.5",
        canvas_size=(1242, 2688),
        title_size=88,
        subtitle_size=45,
        icon_size=120,
        title_y=286,
        subtitle_gap=34,
        keyboard_crop_y=1535,
        keyboard_blur_height=145,
        keyboard_width=1140,
        keyboard_bottom_margin=52,
        alphabet_width=930,
        alphabet_y=626,
        corner_radius=76,
    ),
    DeviceLayout(
        source_name="ipad",
        output_name="ipad-13",
        canvas_size=(2064, 2752),
        title_size=108,
        subtitle_size=58,
        icon_size=132,
        title_y=210,
        subtitle_gap=34,
        keyboard_crop_y=1745,
        keyboard_blur_height=0,
        keyboard_width=1930,
        keyboard_bottom_margin=64,
        alphabet_width=1690,
        alphabet_y=462,
        corner_radius=72,
    ),
)


def interpolate(first: int, second: int, progress: float) -> int:
    return round(first + (second - first) * progress)


def create_background(size: tuple[int, int]) -> Image.Image:
    width, height = size
    background = Image.new("RGB", size)
    draw = ImageDraw.Draw(background)

    for y in range(height):
        progress = y / max(height - 1, 1)
        color = tuple(
            interpolate(start, end, progress)
            for start, end in zip(BACKGROUND_TOP, BACKGROUND_BOTTOM)
        )
        draw.line((0, y, width, y), fill=color)

    # Размытые световые пятна связывают холодный интерфейс с тёплой иконкой,
    # не отвлекая внимание от заголовка и содержимого приложения.
    glow = Image.new("RGBA", size, (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    glow_draw.ellipse(
        (-width * 0.22, -height * 0.10, width * 0.52, height * 0.33),
        fill=(248, 198, 106, 65),
    )
    glow_draw.ellipse(
        (width * 0.60, height * 0.08, width * 1.18, height * 0.58),
        fill=(103, 232, 249, 40),
    )
    glow = glow.filter(ImageFilter.GaussianBlur(radius=width * 0.12))
    return Image.alpha_composite(background.convert("RGBA"), glow)


def add_decorative_glyphs(canvas: Image.Image) -> None:
    width, height = canvas.size
    glyph_font = ImageFont.truetype(str(GLYPH_FONT_PATH), round(width * 0.18))
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    positions = (
        (-round(width * 0.07), round(height * 0.18)),
        (round(width * 0.73), round(height * 0.10)),
        (round(width * 0.82), round(height * 0.60)),
        (-round(width * 0.05), round(height * 0.72)),
    )

    for index, position in enumerate(positions):
        draw.text(position, GLYPHS[index * 3], font=glyph_font, fill=(255, 255, 255, 18))

    canvas.alpha_composite(layer.filter(ImageFilter.GaussianBlur(radius=2)))


def add_manuscript_fragment(canvas: Image.Image) -> None:
    """Добавляет в свободную область фрагмент древней рукописи."""
    width, height = canvas.size

    # Мариинское Евангелие XI века действительно написано глаголицей. Берём
    # только внутреннюю область со строками, без краёв пергамента, а затем
    # отделяем тёмные чернила от светлой поверхности страницы.
    manuscript = Image.open(MANUSCRIPT_PATH).convert("RGB")
    fragment = manuscript.crop((165, 140, 1150, 690))
    ink_mask = ImageOps.grayscale(fragment).point(
        lambda brightness: max(0, min(255, (180 - brightness) * 2))
    )
    target_width = round(width * 1.35)
    target_height = round(ink_mask.height * target_width / ink_mask.width)
    ink_mask = ink_mask.resize(
        (target_width, target_height),
        Image.Resampling.LANCZOS,
    )
    edge_mask = Image.new("L", ink_mask.size, 0)
    inset = round(target_width * 0.055)
    ImageDraw.Draw(edge_mask).rounded_rectangle(
        (inset, inset, ink_mask.width - inset, ink_mask.height - inset),
        radius=round(ink_mask.height * 0.14),
        fill=255,
    )
    edge_mask = edge_mask.filter(ImageFilter.GaussianBlur(radius=round(width * 0.055)))
    ink_mask = ImageChops.multiply(ink_mask, edge_mask)

    visible_mask = ink_mask.point(lambda alpha: round(alpha * 0.86))
    fragment = Image.new("RGBA", ink_mask.size, (255, 207, 112, 0))
    fragment.putalpha(visible_mask)

    fragment_x = (width - fragment.width) // 2
    fragment_y = round(height * 0.205)
    canvas.alpha_composite(fragment, (fragment_x, fragment_y))


def fit_font(text: str, initial_size: int, maximum_width: int) -> ImageFont.FreeTypeFont:
    size = initial_size

    while size >= 36:
        font = ImageFont.truetype(str(TEXT_FONT_PATH), size)
        left, _, right, _ = font.getbbox(text)
        if right - left <= maximum_width:
            return font
        size -= 2

    return ImageFont.truetype(str(TEXT_FONT_PATH), 36)


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    y: int,
    font: ImageFont.FreeTypeFont,
    fill: str,
    canvas_width: int,
) -> int:
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    text_width = right - left
    text_height = bottom - top
    x = (canvas_width - text_width) // 2
    draw.text((x, y - top), text, font=font, fill=fill)
    return y + text_height


def add_header(
    canvas: Image.Image,
    layout: DeviceLayout,
    title: str,
    subtitle: str,
) -> None:
    width, _ = canvas.size
    draw = ImageDraw.Draw(canvas)
    icon = Image.open(APP_ICON_PATH).convert("RGB")
    icon = ImageOps.fit(icon, (layout.icon_size, layout.icon_size), Image.Resampling.LANCZOS)
    icon_mask = Image.new("L", icon.size, 0)
    ImageDraw.Draw(icon_mask).rounded_rectangle(
        (0, 0, layout.icon_size - 1, layout.icon_size - 1),
        radius=round(layout.icon_size * 0.23),
        fill=255,
    )
    icon_x = (width - layout.icon_size) // 2
    icon_y = 82 if layout.source_name == "iphone" else 54
    canvas.paste(icon, (icon_x, icon_y), icon_mask)

    title_font = fit_font(title, layout.title_size, width - round(width * 0.12))
    subtitle_font = fit_font(subtitle, layout.subtitle_size, width - round(width * 0.16))
    title_bottom = draw_centered_text(
        draw=draw,
        text=title,
        y=layout.title_y,
        font=title_font,
        fill=TITLE_COLOR,
        canvas_width=width,
    )
    draw_centered_text(
        draw=draw,
        text=subtitle,
        y=title_bottom + layout.subtitle_gap,
        font=subtitle_font,
        fill=SUBTITLE_COLOR,
        canvas_width=width,
    )

    accent_width = round(width * 0.11)
    accent_y = title_bottom + layout.subtitle_gap + layout.subtitle_size + 40
    draw.rounded_rectangle(
        (
            (width - accent_width) // 2,
            accent_y,
            (width + accent_width) // 2,
            accent_y + 8,
        ),
        radius=4,
        fill=GOLD_COLOR,
    )


def paste_rounded_with_shadow(
    canvas: Image.Image,
    image: Image.Image,
    position: tuple[int, int],
    radius: int,
    border_width: int,
) -> None:
    x, y = position
    mask = Image.new("L", image.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, image.width - 1, image.height - 1),
        radius=radius,
        fill=255,
    )

    shadow_padding = max(36, radius)
    shadow = Image.new(
        "RGBA",
        (image.width + shadow_padding * 2, image.height + shadow_padding * 2),
        (0, 0, 0, 0),
    )
    shadow_mask = Image.new("L", shadow.size, 0)
    ImageDraw.Draw(shadow_mask).rounded_rectangle(
        (
            shadow_padding,
            shadow_padding,
            shadow_padding + image.width,
            shadow_padding + image.height,
        ),
        radius=radius,
        fill=190,
    )
    shadow_mask = shadow_mask.filter(ImageFilter.GaussianBlur(radius=28))
    shadow.putalpha(shadow_mask)
    shadow_color = Image.new("RGBA", shadow.size, (1, 7, 28, 185))
    shadow_color.putalpha(shadow_mask)
    canvas.alpha_composite(shadow_color, (x - shadow_padding, y - shadow_padding + 18))

    canvas.paste(image, (x, y), mask)
    border = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    border_draw = ImageDraw.Draw(border)
    border_draw.rounded_rectangle(
        (x, y, x + image.width - 1, y + image.height - 1),
        radius=radius,
        outline=(255, 255, 255, 85),
        width=border_width,
    )
    canvas.alpha_composite(border)


def render_keyboard(
    source: Image.Image,
    layout: DeviceLayout,
    title: str,
    subtitle: str,
) -> Image.Image:
    canvas = create_background(layout.canvas_size)
    add_manuscript_fragment(canvas)
    add_header(canvas, layout, title, subtitle)

    crop_y = min(layout.keyboard_crop_y, source.height - 1)
    keyboard = source.crop((0, crop_y, source.width, source.height)).convert("RGB")

    if layout.keyboard_blur_height > 0:
        # У iPhone полупрозрачная верхняя часть клавиатуры сохраняет размытый
        # текст приложения. Дополнительное размытие оставляет только поверхность
        # клавиатуры и не затрагивает ряды клавиш.
        blur_height = min(layout.keyboard_blur_height, keyboard.height)
        blurred_band = keyboard.crop((0, 0, keyboard.width, blur_height)).filter(
            ImageFilter.GaussianBlur(radius=26)
        )
        keyboard.paste(blurred_band, (0, 0))

    target_height = round(keyboard.height * layout.keyboard_width / keyboard.width)
    keyboard = keyboard.resize((layout.keyboard_width, target_height), Image.Resampling.LANCZOS)
    x = (layout.canvas_size[0] - keyboard.width) // 2
    y = layout.canvas_size[1] - layout.keyboard_bottom_margin - keyboard.height
    paste_rounded_with_shadow(
        canvas=canvas,
        image=keyboard,
        position=(x, y),
        radius=layout.corner_radius,
        border_width=3,
    )
    return canvas.convert("RGB")


def render_alphabet(
    source: Image.Image,
    layout: DeviceLayout,
    title: str,
    subtitle: str,
) -> Image.Image:
    canvas = create_background(layout.canvas_size)
    add_decorative_glyphs(canvas)
    add_header(canvas, layout, title, subtitle)

    target_height = round(source.height * layout.alphabet_width / source.width)
    screen = source.convert("RGB").resize(
        (layout.alphabet_width, target_height),
        Image.Resampling.LANCZOS,
    )
    x = (layout.canvas_size[0] - screen.width) // 2
    paste_rounded_with_shadow(
        canvas=canvas,
        image=screen,
        position=(x, layout.alphabet_y),
        radius=layout.corner_radius,
        border_width=3,
    )
    return canvas.convert("RGB")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview-locale")
    parser.add_argument(
        "--preview-device",
        choices=tuple(layout.output_name for layout in DEVICE_LAYOUTS),
    )
    parser.add_argument("--preview-output", type=Path)
    return parser.parse_args()


def render_preview(
    copy: dict[str, dict[str, str]],
    locale: str,
    device: str,
    output: Path,
) -> None:
    if locale not in copy:
        raise SystemExit(f"Неизвестная локаль: {locale}")

    layout = next(item for item in DEVICE_LAYOUTS if item.output_name == device)
    source = Image.open(RAW_ROOT / layout.source_name / locale / "keyboard.png")
    texts = copy[locale]
    output.parent.mkdir(parents=True, exist_ok=True)
    render_keyboard(
        source=source,
        layout=layout,
        title=texts["keyboardTitle"],
        subtitle=texts["keyboardSubtitle"],
    ).save(output, format="PNG", optimize=True)
    print(f"Создан предварительный снимок: {output}")


def main() -> None:
    arguments = parse_arguments()
    copy = json.loads(COPY_PATH.read_text(encoding="utf-8"))["localizations"]

    if arguments.preview_locale is not None:
        if arguments.preview_device is None or arguments.preview_output is None:
            raise SystemExit(
                "Для предварительного снимка нужны --preview-device и --preview-output"
            )
        render_preview(
            copy=copy,
            locale=arguments.preview_locale,
            device=arguments.preview_device,
            output=arguments.preview_output,
        )
        return

    manifest: list[dict[str, object]] = []

    for locale, texts in copy.items():
        for layout in DEVICE_LAYOUTS:
            source_directory = RAW_ROOT / layout.source_name / locale
            output_directory = OUTPUT_ROOT / locale / layout.output_name
            output_directory.mkdir(parents=True, exist_ok=True)

            keyboard_source = Image.open(source_directory / "keyboard.png")
            keyboard_output = output_directory / "01-keyboard.png"
            render_keyboard(
                source=keyboard_source,
                layout=layout,
                title=texts["keyboardTitle"],
                subtitle=texts["keyboardSubtitle"],
            ).save(keyboard_output, format="PNG", optimize=True)

            alphabet_source = Image.open(source_directory / "alphabet.png")
            alphabet_output = output_directory / "02-alphabet.png"
            render_alphabet(
                source=alphabet_source,
                layout=layout,
                title=texts["alphabetTitle"],
                subtitle=texts["alphabetSubtitle"],
            ).save(alphabet_output, format="PNG", optimize=True)

            for output in (keyboard_output, alphabet_output):
                manifest.append(
                    {
                        "locale": locale,
                        "device": layout.output_name,
                        "file": str(output.relative_to(ROOT)),
                        "width": layout.canvas_size[0],
                        "height": layout.canvas_size[1],
                        "sha256": sha256(output),
                    }
                )

    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Создано снимков: {len(manifest)}")


if __name__ == "__main__":
    main()
