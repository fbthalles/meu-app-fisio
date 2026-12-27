"""O editor e o laudo usam os mesmos pontos e a mesma legenda bilateral."""
from .clinical import ZONAS

# Vista esquemática, com o hálux voltado para a linha média.
CONTORNO = [
    (80, 40), (84, 64), (84, 86), (80, 99), (76, 110), (77, 126),
    (73, 137), (65, 149), (60, 164), (63, 180), (69, 191), (72, 201),
    (74, 211), (78, 217), (85, 218), (90, 215), (90, 207), (92, 220),
    (97, 225), (104, 225), (109, 222), (108, 211), (111, 227), (116, 232),
    (124, 232), (129, 228), (128, 213), (132, 232), (137, 237), (146, 237),
    (152, 230), (151, 209), (156, 228), (162, 233), (172, 233), (180, 228),
    (182, 216), (180, 202), (173, 189), (165, 180), (156, 170), (148, 155),
    (143, 139), (146, 122), (149, 113), (148, 104), (142, 94), (139, 79),
    (139, 61), (142, 40),
]
PONTOS = [(91, 111), (136, 111), (114, 91), (81, 141), (109, 137),
          (88, 191), (132, 166), (78, 166), (144, 198)]


def orientar(pontos, lado):
    return [(230 - x if lado == 'Esquerdo' else x, y) for x, y in pontos]


def zona_clicada(clique, lado):
    if not clique or not clique.get('width') or not clique.get('height'):
        return None
    x = clique['x'] * 230 / clique['width']
    y = clique['y'] * 250 / clique['height']
    for zona, (cx, cy) in zip(ZONAS, orientar(PONTOS, lado)):
        if (cx-x)**2 + (cy-y)**2 <= 12**2:
            return zona


def desenho(lado, selecionadas):
    from PIL import Image, ImageDraw, ImageFont
    imagem = Image.new('RGB', (460, 500), 'white')
    caneta = ImageDraw.Draw(imagem)
    contorno = [(2*x, 2*y) for x, y in orientar(CONTORNO, lado)]
    caneta.polygon(contorno, fill='#eaf3f3', outline='#103e55', width=4)
    fonte = ImageFont.load_default(size=25)
    for i, (zona, (x, y)) in enumerate(zip(ZONAS, orientar(PONTOS, lado)), 1):
        cor = '#c54c20' if zona in selecionadas else '#166574'
        caneta.ellipse((2*x-23, 2*y-23, 2*x+23, 2*y+23), fill=cor, outline='white', width=2)
        caneta.text((2*x, 2*y), str(i), fill='white', anchor='mm', font=fonte)
    return imagem
