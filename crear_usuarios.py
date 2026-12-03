# crear_usuarios.py - crea un administrador y un usuario de consulta (ejecutar una sola vez)
import bcrypt
import carga


def crear(nombre, correo, clave, perfil):
    h = bcrypt.hashpw(clave.encode(), bcrypt.gensalt()).decode()
    conn = carga.conectar()
    cur = conn.cursor()
    cur.execute("INSERT INTO usuario(nombre,correo,clave_hash,perfil) VALUES (%s,%s,%s,%s)",
                (nombre, correo, h, perfil))
    conn.commit()
    conn.close()


crear("Administrador", "admin@metrobahia.com", input("Clave admin: "), "administrador")
crear("Director de operaciones", "director@metrobahia.com", input("Clave consulta: "), "consulta")
print("Usuarios creados")
