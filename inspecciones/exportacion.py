"""Selección de formatos compartida por los informes de inspección."""
import streamlit as st

ACTUAL = "JN Digital (actual)"
CLASICO = "Clásico"
AMBOS = "Ambos"
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def opciones(prefijo):
    modo = st.radio("Formato de exportación", [ACTUAL, CLASICO, AMBOS],
                    key=prefijo+"_formato", horizontal=True)
    sigla = ""
    if modo != ACTUAL:
        sigla = st.text_input("Sigla de planta para el nombre del archivo clásico (opcional)",
                              placeholder="Se usará la unidad del informe", key=prefijo+"_sigla", max_chars=55)
        st.caption("El formato clásico muestra la fecha de inspección. La fecha de envío y la revisión "
                   "van en el nombre del archivo. La posición de las firmas se adapta al formato clásico.")
    return modo, sigla


def preparar(modo, sigla, argumentos, generar_pdf, generar_word):
    resultado = {}
    if modo != CLASICO:
        resultado["pdf"] = generar_pdf(*argumentos).getvalue()
        resultado["word"] = generar_word(*argumentos).getvalue()
    if modo != ACTUAL:
        from . import clasico
        args = argumentos if len(argumentos) == 6 else (*argumentos, (None,)*3)
        resultado["clasico"] = {
            "nombre": clasico.nombre(args[0], sigla),
            "word": clasico.word(*args),
            "pdf": clasico.pdf(*args),
        }
    return resultado


def descargas(preparado, nombre_actual):
    def botones(datos, base, sufijo):
        pdf, word = st.columns(2)
        pdf.download_button("Descargar PDF"+sufijo, datos["pdf"], base+".pdf", "application/pdf",
                            use_container_width=True)
        word.download_button("Descargar Word"+sufijo, datos["word"], base+".docx", WORD,
                             use_container_width=True)

    if "pdf" in preparado:
        botones(preparado, nombre_actual, " JN Digital" if "clasico" in preparado else "")
    if "clasico" in preparado:
        datos = preparado["clasico"]
        botones(datos, datos["nombre"], " clásico")
