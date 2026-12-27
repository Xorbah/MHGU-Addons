"""Greatbow equipment art, on the same doubled pixel grid as GU weapon types."""
from PIL import Image, ImageDraw, ImageFilter

GREATBOW_CELLS = ((352, 64, 32), (352, 976, 48))


def greatbow_icon(size):
    grid = size // 2
    image = Image.new('RGBA', (grid, grid))
    draw = ImageDraw.Draw(image)

    def points(*coords):
        return [(round(x * (grid - 1) / 23), round(y * (grid - 1) / 23)) for x, y in coords]

    def facet(shade, *coords):
        draw.polygon(points(*coords), fill=(shade, shade, shade, 255))

    def stroke(shade, *coords):
        draw.line(points(*coords), fill=(shade, shade, shade, 255))

    # Draw the braced bow in profile. Leave open space below the shaft.
    stroke(148, (13, 2), (2, 11), (5, 20))
    facet(117, (12, 1), (16, 2), (18, 5), (17, 7), (13, 10),
          (12, 13), (10, 17), (4, 22), (6, 16), (9, 12),
          (10, 9), (14, 6), (15, 4))
    facet(194, (12, 1), (16, 2), (17, 4), (15, 4))
    stroke(255, (13, 1), (15, 2))
    facet(148, (17, 5), (16, 8), (12, 10), (11, 10), (14, 7))
    facet(194, (9, 14), (11, 14), (9, 17), (5, 21))
    stroke(255, (9, 15), (6, 19))
    # Outline the greatarrow separately to separate the grip from the shaft.
    stroke(0, (2, 10), (18, 10))
    stroke(0, (2, 12), (18, 12))
    stroke(194, (2, 11), (18, 11))
    facet(148, (1, 9), (4, 9), (6, 11), (3, 11))
    facet(117, (15, 8), (22, 11), (15, 14), (16, 11))
    facet(255, (15, 8), (21, 11), (17, 11))
    outline = Image.new('RGBA', image.size)
    outline.putalpha(image.getchannel('A').filter(ImageFilter.MaxFilter(3)))
    outline.alpha_composite(image)
    return outline.resize((size, size), Image.Resampling.NEAREST)
