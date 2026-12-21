"""Tests del mini-bash y del sistema de ficheros virtual (no necesitan base de datos)."""

from unittest import TestCase

from retos.objetivos import cumplido
from retos.shell import Shell, aplicar_modo, tokenizar
from retos.vfs import SistemaFicheros


def nueva_shell(fs=None, usuario="alumno"):
    return Shell(SistemaFicheros.desde_definicion(fs or {}, usuario))


class TokenizadorTests(TestCase):
    def test_comillas_y_operadores(self):
        t = tokenizar('echo "hola mundo" > f.txt && cat f.txt', {})
        self.assertEqual([x.texto for x in t], ["echo", "hola mundo", ">", "f.txt", "&&", "cat", "f.txt"])
        self.assertTrue(t[1].literal)

    def test_variables(self):
        t = tokenizar("echo $HOME '$HOME'", {"HOME": "/home/ana"})
        self.assertEqual([x.texto for x in t], ["echo", "/home/ana", "$HOME"])

    def test_2_redirige_errores(self):
        t = tokenizar("ls x 2> err.txt", {})
        self.assertEqual(t[2].texto, "2>")


class ShellTests(TestCase):
    def test_mkdir_cd_pwd(self):
        sh = nueva_shell()
        sh.ejecutar("mkdir -p a/b/c")
        sh.ejecutar("cd a/b")
        self.assertEqual(sh.ejecutar("pwd"), "/home/alumno/a/b")
        sh.ejecutar("cd ..")
        self.assertEqual(sh.cwd, "/home/alumno/a")
        sh.ejecutar("cd")
        self.assertEqual(sh.cwd, "/home/alumno")

    def test_nombres_con_espacios(self):
        sh = nueva_shell()
        sh.ejecutar('mkdir "Zorin OS"')
        sh.ejecutar("mkdir Dream\\ Studio")
        self.assertEqual(sh.ejecutar("ls"), "'Dream Studio'  'Zorin OS'")

    def test_redireccion_y_append(self):
        sh = nueva_shell()
        sh.ejecutar("echo uno > f.txt")
        sh.ejecutar("echo dos >> f.txt")
        self.assertEqual(sh.ejecutar("cat f.txt"), "uno\ndos")
        self.assertEqual(sh.ejecutar("wc -l f.txt"), "2 f.txt")

    def test_tuberias(self):
        sh = nueva_shell({"~/n.txt": "b\na\nb\nc\n"})
        self.assertEqual(sh.ejecutar("cat n.txt | sort | uniq"), "a\nb\nc")
        self.assertEqual(sh.ejecutar("sort -u n.txt | wc -l"), "3")
        self.assertEqual(sh.ejecutar("grep -c b n.txt"), "2")

    def test_and_or(self):
        sh = nueva_shell()
        self.assertIn("No existe", sh.ejecutar("cd nada && echo si"))
        self.assertNotIn("si", sh.ejecutar("cd nada && echo si"))
        self.assertTrue(sh.ejecutar("cd nada || echo plan_b").endswith("plan_b"))

    def test_cp_mv_rm(self):
        sh = nueva_shell({"~/a/f.txt": "x"})
        sh.ejecutar("cp -r a b")
        sh.ejecutar("mv b/f.txt b/g.txt")
        self.assertEqual(sh.ejecutar("ls b"), "g.txt")
        self.assertIn("Es un directorio", sh.ejecutar("rm a"))
        sh.ejecutar("rm -r a")
        self.assertFalse(sh.fs.existe("/home/alumno/a"))

    def test_cp_sin_r_omite_directorio(self):
        sh = nueva_shell({"~/a/": {}})
        self.assertIn("-r no especificado", sh.ejecutar("cp a b"))

    def test_comodines(self):
        sh = nueva_shell({"~/a.txt": "", "~/b.txt": "", "~/c.log": ""})
        self.assertEqual(sh.ejecutar("ls *.txt"), "a.txt\nb.txt")
        sh.ejecutar("rm *.txt")
        self.assertEqual(sh.ejecutar("ls"), "c.log")

    def test_ocultos(self):
        sh = nueva_shell({"~/.secreto": "", "~/visible": ""})
        self.assertEqual(sh.ejecutar("ls"), "visible")
        self.assertIn(".secreto", sh.ejecutar("ls -a"))

    def test_enlace_simbolico(self):
        sh = nueva_shell({"~/datos/f.txt": "hola"})
        sh.ejecutar("ln -s datos atajo")
        self.assertEqual(sh.ejecutar("cat atajo/f.txt"), "hola")
        self.assertIn("atajo -> datos", sh.ejecutar("ls -l"))

    def test_find(self):
        sh = nueva_shell({"~/x/a.mp3": "", "~/x/y/b.MP3": "", "~/x/c.txt": ""})
        self.assertEqual(sh.ejecutar("find x -name '*.mp3'"), "x/a.mp3")
        self.assertEqual(sh.ejecutar("find x -iname '*.mp3'"), "x/a.mp3\nx/y/b.MP3")
        self.assertEqual(sh.ejecutar("find x -type d"), "x\nx/y")

    def test_cut(self):
        sh = nueva_shell({"~/p.csv": "ana;30;Tenerife\nluis;25;Gran Canaria\n"})
        self.assertEqual(sh.ejecutar("cut -d ';' -f 1,3 p.csv"), "ana;Tenerife\nluis;Gran Canaria")

    def test_permisos_script(self):
        sh = nueva_shell({"~/s.sh": {"contenido": "#!/bin/bash", "salida": "OK"}})
        self.assertIn("Permiso denegado", sh.ejecutar("./s.sh"))
        sh.ejecutar("chmod u+x s.sh")
        self.assertEqual(sh.ejecutar("./s.sh"), "OK")

    def test_chown_necesita_sudo(self):
        sh = nueva_shell({"~/f": ""})
        self.assertIn("Operación no permitida", sh.ejecutar("chown root f"))
        sh.ejecutar("sudo chown ana:rrhh f")
        self.assertEqual(sh.ejecutar('stat -c "%U:%G" f'), "ana:rrhh")

    def test_fichero_sin_lectura(self):
        sh = nueva_shell({"/etc/secreto": {"contenido": "x", "modo": "600"}})
        self.assertIn("Permiso denegado", sh.ejecutar("cat /etc/secreto"))
        self.assertEqual(sh.ejecutar("sudo cat /etc/secreto"), "x")

    def test_orden_desconocida(self):
        self.assertEqual(nueva_shell().ejecutar("dir"), "dir: orden no encontrada")

    def test_tree(self):
        sh = nueva_shell({"~/r/a/f.txt": "", "~/r/b/": {}})
        salida = sh.ejecutar("tree r")
        self.assertIn("├── a", salida)
        self.assertIn("2 directories, 1 files", salida)

    def test_estado_serializable(self):
        import json

        sh = nueva_shell({"~/f": "x"})
        sh.ejecutar("mkdir d")
        copia = Shell.desde_dict(json.loads(json.dumps(sh.a_dict())))
        self.assertEqual(copia.ejecutar("ls"), "d  f")


class ModoTests(TestCase):
    def test_octal_y_simbolico(self):
        self.assertEqual(aplicar_modo("644", "755", False), "755")
        self.assertEqual(aplicar_modo("644", "u+x", False), "744")
        self.assertEqual(aplicar_modo("666", "go-w", False), "644")
        self.assertEqual(aplicar_modo("640", "o=r", False), "644")
        self.assertEqual(aplicar_modo("600", "a+X", False), "600")
        self.assertEqual(aplicar_modo("700", "a+X", True), "711")


class ObjetivosTests(TestCase):
    def test_tipos(self):
        sh = nueva_shell({"~/f.txt": "hola"})
        sh.ejecutar("mkdir d")
        sh.ejecutar("chmod 600 f.txt")
        sh.ejecutar("ln -s d enl")
        self.assertTrue(cumplido({"existe_dir": "~/d"}, sh))
        self.assertTrue(cumplido({"existe_fichero": "/home/alumno/f.txt"}, sh))
        self.assertTrue(cumplido({"no_existe": "~/nada"}, sh))
        self.assertTrue(cumplido({"permisos": ["~/f.txt", "600"]}, sh))
        self.assertTrue(cumplido({"contiene": ["~/f.txt", "hola"]}, sh))
        self.assertTrue(cumplido({"enlace": ["~/enl", "~/d"]}, sh))
        self.assertTrue(cumplido({"comando": r"chmod 600 .*"}, sh))
        self.assertFalse(cumplido({"permisos": ["~/f.txt", "644"]}, sh))


class RedireccionesAvanzadasTests(TestCase):
    def test_dev_null_y_2_a_1(self):
        sh = nueva_shell()
        self.assertEqual(sh.ejecutar("ls noexiste 2> /dev/null"), "")
        sh.ejecutar("ls noexiste > todo.txt 2>&1")
        self.assertIn("No existe", sh.ejecutar("cat todo.txt"))
        # El orden importa: aquí stderr va a la pantalla y el fichero queda vacío
        self.assertIn("No existe", sh.ejecutar("ls noexiste 2>&1 > otro.txt"))
        self.assertEqual(sh.ejecutar("cat otro.txt"), "")
        sh.ejecutar("ls noexiste &> todo.txt")
        self.assertIn("No existe", sh.ejecutar("cat todo.txt"))

    def test_tee(self):
        sh = nueva_shell()
        self.assertEqual(sh.ejecutar("echo hola | tee f.txt"), "hola")
        self.assertEqual(sh.ejecutar("cat f.txt"), "hola")

    def test_tar_crear_listar_extraer(self):
        sh = nueva_shell({"~/docs/a.txt": "A", "~/docs/sub/b.txt": "B"})
        sh.ejecutar("tar czf copia.tar.gz docs")
        self.assertIn("docs/sub/b.txt", sh.ejecutar("tar tzf copia.tar.gz"))
        sh.ejecutar("rm -r docs")
        sh.ejecutar("tar xzf copia.tar.gz")
        self.assertEqual(sh.ejecutar("cat docs/sub/b.txt"), "B")

    def test_gzip(self):
        sh = nueva_shell({"~/log.txt": "x"})
        sh.ejecutar("gzip log.txt")
        self.assertEqual(sh.ejecutar("ls"), "log.txt.gz")
        sh.ejecutar("gunzip log.txt.gz")
        self.assertEqual(sh.ejecutar("cat log.txt"), "x")


class UsuariosTests(TestCase):
    def test_crear_usuario_y_grupos(self):
        sh = nueva_shell()
        self.assertIn("Permiso denegado", sh.ejecutar("groupadd rrhh"))
        sh.ejecutar("sudo groupadd rrhh")
        sh.ejecutar("sudo useradd -m -s /bin/bash -G rrhh marta")
        self.assertTrue(sh.fs.es_dir("/home/marta"))
        self.assertEqual(sh.ejecutar("groups marta"), "marta : marta rrhh")
        self.assertIn("marta:x:", sh.ejecutar("getent passwd marta"))
        self.assertTrue(cumplido({"en_grupo": ["marta", "rrhh"]}, sh))
        self.assertTrue(cumplido({"shell": ["marta", "/bin/bash"]}, sh))

    def test_usermod_aG_no_quita_grupos(self):
        sh = nueva_shell()
        sh.ejecutar("sudo groupadd a; sudo groupadd b")
        sh.ejecutar("sudo usermod -aG a alumno")
        sh.ejecutar("sudo usermod -aG b alumno")
        self.assertEqual(sh.ejecutar("groups"), "alumno : alumno sudo a b")
        sh.ejecutar("sudo usermod -G b alumno")  # sin -a reemplaza
        self.assertEqual(sh.ejecutar("groups"), "alumno : alumno b")

    def test_bloquear_y_borrar(self):
        sh = nueva_shell()
        sh.ejecutar("sudo useradd -m becario")
        sh.ejecutar("sudo usermod -L becario")
        self.assertTrue(cumplido({"bloqueado": "becario"}, sh))
        self.assertIn(" L ", sh.ejecutar("sudo passwd -S becario"))
        sh.ejecutar("sudo userdel -r becario")
        self.assertTrue(cumplido({"no_usuario": "becario"}, sh))
        self.assertFalse(sh.fs.existe("/home/becario"))

    def test_id(self):
        self.assertEqual(nueva_shell().ejecutar("id"), "uid=1000(alumno) gid=1000(alumno) grupos=1000(alumno),27(sudo)")


class CronTests(TestCase):
    def test_instalar_y_listar(self):
        sh = nueva_shell()
        self.assertIn("no crontab", sh.ejecutar("crontab -l"))
        sh.ejecutar('echo "0 2 * * 1 uptime >> ~/carga.txt" | crontab -')
        self.assertIn("0 2 * * 1", sh.ejecutar("crontab -l"))
        self.assertTrue(cumplido({"cron": ["alumno", r"0 2 \* \* (1|mon) .*uptime.*"]}, sh))

    def test_linea_mala(self):
        sh = nueva_shell()
        self.assertIn("errors in crontab", sh.ejecutar('echo "cada lunes uptime" | crontab -'))

    def test_desde_fichero(self):
        sh = nueva_shell()
        sh.ejecutar('echo "@reboot ~/arranque.sh" > tareas')
        sh.ejecutar('echo "0 3 10,20,30 * * find /tmp -mtime +30 -delete" >> tareas')
        sh.ejecutar("crontab tareas")
        self.assertEqual(sh.ejecutar("crontab -l | wc -l"), "2")
