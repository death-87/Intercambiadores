from io import BytesIO
from unittest import TestCase

from PIL import Image
from streamlit.testing.v1 import AppTest


def galeria():
    import streamlit as st
    from inspecciones import fotos_visuales as fv
    fotos = st.session_state[fv.FOTOS]
    for i, (datos, titulo) in enumerate(fotos):
        clave = fv.clave_foto(i, datos)
        registro = st.session_state["marcas_visuales"].setdefault(clave, {})
        giro = registro.get("giro", 0)
        fv.barra_foto(i, len(fotos), clave, giro, fv.orientada(datos, giro), registro)
        st.session_state.setdefault(f"img_resguardada_{i}", titulo)
        st.text_input("Título", key=f"img_resguardada_{i}")


def foto(color):
    buf = BytesIO()
    Image.new("RGB", (120, 80), color).save(buf, "PNG")
    return buf.getvalue()


class BarraFotos(TestCase):
    def test_mover_girar_restaurar_y_quitar(self):
        from inspecciones.fotos_visuales import FOTOS, clave_foto
        app = AppTest.from_file(__file__, default_timeout=15)
        estado = app.session_state
        primera = foto("red")
        estado[FOTOS] = [(primera, "A"), (foto("blue"), "B")]
        puntos = [[30, 40], [100, 200]]
        marca = dict(tipo="Flecha", color="#123456", g=4, p=puntos)
        estado["marcas_visuales"] = {clave_foto(0, primera): {"marcas": [marca]}}
        app.run()
        self.assertTrue(app.button(key="antes_0").disabled)
        self.assertTrue(app.button(key="despues_1").disabled)
        app.button(key="der_0").click().run()
        self.assertFalse(app.button(key="restaurar_0").disabled)
        app.button(key="restaurar_0").click().run()
        app.button(key="despues_0").click().run()
        self.assertEqual(app.text_input(key="img_resguardada_1").value, "A")
        capa = estado["marcas_visuales"][clave_foto(1, primera)]
        self.assertEqual(capa["giro"], 0)
        self.assertEqual(capa["marcas"][0]["p"], puntos)
        app.button(key="quitar_0").click().run()
        self.assertEqual(estado[FOTOS], [(primera, "A")])
        self.assertFalse(app.exception)


if __name__ == '__main__':
    galeria()
