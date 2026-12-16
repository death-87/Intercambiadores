import unittest
from datetime import date
from io import BytesIO

from openpyxl import Workbook, load_workbook
from inspecciones.agregar_equipo import anexar, planificar
from inspecciones.importar_informe import analizar, aplicar
from inspecciones.maestro_uniones import leer, anexo, preparar


class Importacion(unittest.TestCase):
    def test_agregar(self):
        estado = dict(tag="VARIOS", fecha=date.today(), ot="OT", unidad="LPG2",
                      fotos_manuales=["foto"], esquemas_manuales=["esquema"],
                      cant_subpuntos_sec_1=2, tit_1_2="C-904", cont_1_2="Original",
                      cant_subpuntos_sec_3=1, tit_3_1="C-904", cont_3_1="Hallazgos",
                      exportacion_visual="vieja")
        texto = "TAG: C-908\n1. Antecedentes\n1.1 C-908\nNuevo\n3. Resultados de la inspección\n3.1 C-908\nDetalle"
        datos, sec = analizar(texto)
        continuacion = texto.replace("1.1 ", "1.3 ").replace("3.1 ", "3.2 ")
        self.assertEqual(analizar(continuacion, agregar=True), (datos,sec))
        with self.assertRaises(ValueError):
            analizar(continuacion)
        origen = {n: [(p["titulo"], p["contenido"]) for p in lista] for n,lista in sec.items()}
        antes = estado.copy()
        anexar(estado, planificar(estado, origen))
        for k,v in antes.items():
            if not k.startswith("cant_") and k!="exportacion_visual":
                self.assertEqual(estado[k],v)
        self.assertNotIn("exportacion_visual",estado)
        self.assertEqual(estado["tit_1_3"],"C-908")
        self.assertEqual(estado["cont_3_2"],"Detalle")
        self.assertFalse(planificar(estado, origen))
        aplicar(estado, [], datos, sec)
        self.assertEqual(estado["cant_subpuntos_sec_1"],1)
        self.assertEqual(estado["tag"],"C-908")

    def test_maestro(self):
        for separado in (True,False):
            libro=Workbook()
            libro.remove(libro.active)
            def hoja(nombre,cab,datos):
                h=libro.create_sheet(nombre)
                for i,t in cab.items():
                    h.cell(4,i,t)
                for i,v in datos.items():
                    h.cell(5,i,v)
            hoja("Visitas",{1:"Visita",2:"TAG",4:"Planta",10:"Puesta a tierra"},
                 {1:"V002",2:"C-908",3:date.today(),4:"LPG2"})
            hoja("Roscas",{3:"Punto",4:"Resultado",6:"Componente",27:"Tipo de conexión",28:"Elemento de montaje"},
                 {1:"V002",3:"R01",4:"Con hallazgo"})
            if separado:
                hoja("Apoyos",{3:"Tipo de apoyo",4:"Cuna",10:"Hormigón"},{1:"V002",3:"Fijo",10:"Fisuras"})
                hoja("Pernos",{3:"Tipo de apoyo",4:"Perno",6:"Resultado",14:"GAP medido (mm)"},
                     {1:"V002",3:"Fijo",4:"P1",6:"Con hallazgo",14:2})
            else:
                hoja("Soportes",{3:"Soporte",4:"Perno",6:"Resultado",12:"Silleta"},
                     {1:"V002",3:"Fijo",4:"P1",6:"Con hallazgo"})
            buf=BytesIO()
            libro.save(buf)
            raw=buf.getvalue()
            seleccion=[leer(raw)["V002"]]
            sec,_=preparar(seleccion)
            self.assertEqual(sec[3][0][0],"C-908")
            exportado=load_workbook(BytesIO(anexo(raw,seleccion)))
            self.assertEqual(exportado.sheetnames,libro.sheetnames)
            if separado:
                self.assertIn("Fisuras", sec[3][0][1])
                self.assertEqual(exportado["Pernos"]["N4"].value,"2")
