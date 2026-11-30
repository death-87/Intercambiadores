"""Vistas interrumpidas de tramos rectos para las hojas de detalle."""
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import Flowable

from piping_core import MEDIDAS


class VistaInterrumpida(Flowable):
    def __init__(self, tramo):
        super().__init__()
        self.tramo = tramo
        self.width = 250 * mm
        self.height = 31 * mm

    def draw(self):
        canvas = self.canv
        tramo = self.tramo
        largo = f"{tramo['lengthMM']:g} mm"
        canvas.setFillColor(colors.HexColor('#17394c'))
        canvas.setStrokeColor(colors.HexColor('#17394c'))
        canvas.setFont('Helvetica-Bold', 10)
        canvas.drawString(5 * mm, 26 * mm, f"{tramo['tag']}  ·  NPS {tramo['nps']:g}")
        x0, x1, x2, x3 = [value * mm for value in (15, 122, 128, 235)]
        y0, y1, dimension_y = [value * mm for value in (6, 14, 21)]
        canvas.setLineWidth(.9)
        for start, end in ((x0, x1), (x2, x3)):
            canvas.line(start, y0, end, y0)
            canvas.line(start, y1, end, y1)
        canvas.line(x0, y0, x0, y1)
        canvas.line(x3, y0, x3, y1)
        canvas.setLineWidth(.45)
        for x in (x1, x2):
            zigzag = canvas.beginPath()
            zigzag.moveTo(x, y0 - mm)
            zigzag.lineTo(x, y0 + 2 * mm)
            zigzag.lineTo(x - 1.5 * mm, y0 + 3 * mm)
            zigzag.lineTo(x + 1.5 * mm, y0 + 5 * mm)
            zigzag.lineTo(x, y0 + 6 * mm)
            zigzag.lineTo(x, y1 + mm)
            canvas.drawPath(zigzag)
        center = (x0 + x3) / 2
        canvas.setFont('Helvetica', 9)
        half_label = canvas.stringWidth(largo, 'Helvetica', 9) / 2 + 3 * mm
        for edge, label_edge, direction in ((x0, center - half_label, 1), (x3, center + half_label, -1)):
            canvas.line(edge, y1 + mm, edge, dimension_y + mm)
            canvas.line(edge, dimension_y, label_edge, dimension_y)
            for offset in (-1, 1):
                canvas.line(edge, dimension_y, edge + direction * 2 * mm, dimension_y + offset * mm)
        canvas.drawCentredString(center, dimension_y - 1 * mm, largo)


def tramos_interrumpibles(diseno):
    componentes = diseno['components']
    ocupados = {
        componente['parentPort'].rsplit(':', 1)[0]
        for componente in componentes
        if componente['parentPort'].endswith(':tap')
    }
    ocupados.update(reparacion['hostId'] for reparacion in diseno.get('repairs', []))
    ocupados.update(anotacion['hostId'] for anotacion in diseno.get('annotations', []))
    ocupados.update(objeto.get('seatPipe') for objeto in diseno.get('externalObjects', []))
    return [
        tramo for tramo in componentes
        if tramo['kind'] == 'pipe'
        and not tramo.get('pipeCurveDeg')
        and tramo.get('outletEnd') != 'vent45'
        and tramo['id'] not in ocupados
        and tramo['lengthMM'] >= 12 * MEDIDAS[tramo['nps']]['odMM']
    ]
