# cambiar_claves.py - cambia la clave de los dos usuarios del tablero
import bcrypt
import carga


def cambiar(correo, clave):
    h = bcrypt.hashpw(clave.encode(), bcrypt.gensalt()).decode()
    conn = carga.conectar()
    cur = conn.cursor()
    cur.execute("UPDATE usuario SET clave_hash=%s WHERE correo=%s", (h, correo))
    print(correo, "->", "clave cambiada" if cur.rowcount else "usuario no encontrado")
    conn.commit()
    conn.close()


cambiar("admin@metrobahia.com", input("Nueva clave admin: "))
cambiar("director@metrobahia.com", input("Nueva clave consulta: "))
