import streamlit as st

st.title("La mia prima app Streamlit")
st.write("Ciao! Questa è un'app semplice.")

nome = st.text_input("Come ti chiami?")
if nome:
    st.write(f"Piacere di conoscerti, {nome}!")