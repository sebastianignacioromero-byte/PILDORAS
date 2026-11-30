#!/usr/bin/env python3
"""Genera el SQL que restaura los datos de Píldoras en un proyecto nuevo de Supabase.

Uso: python3 scripts/respaldo/generar_restauracion.py <carpeta con los CSV> <correo del QF> <carpeta de salida>

La carpeta debe tener los CSV exportados desde Supabase (Table Editor → Export to CSV), cuyos
nombres contengan: medicamentos_rows, principios_activos_rows, medicamento_principios_rows,
criterios_particion_rows, historial_veredictos_rows y reportes_rows.

Escribe varios archivos restaurar-N.sql (de ~150 KB cada uno, para el SQL Editor), que se
ejecutan en orden después de las 6 migraciones de supabase/. Conserva ids y slugs (las
direcciones de las fichas no cambian). Los criterios se enlazan por código, no por id.
"""
import csv
import glob
import os
import sys

TAM_MAX = 150_000


def leer(carpeta, nombre):
    rutas = [r for r in glob.glob(os.path.join(carpeta, '*.csv')) if nombre in os.path.basename(r) and
             (nombre != 'medicamentos_rows' or 'medicamento_principios' not in r)]
    if len(rutas) != 1:
        sys.exit(f'No encontré un único CSV de {nombre} en {carpeta}')
    with open(rutas[0], encoding='utf-8') as f:
        return list(csv.DictReader(f))


def q(v):
    return 'null' if v is None or v == '' else "'" + v.replace("'", "''") + "'"


def b(v):
    return 'true' if v == 'true' else 'false'


def n(v):
    return 'null' if v == '' else v


def main():
    carpeta, correo, salida = sys.argv[1:4]
    meds = leer(carpeta, 'medicamentos_rows')
    pas = leer(carpeta, 'principios_activos_rows')
    mps = leer(carpeta, 'medicamento_principios_rows')
    crits = leer(carpeta, 'criterios_particion_rows')
    hist = leer(carpeta, 'historial_veredictos_rows')
    reps = leer(carpeta, 'reportes_rows')
    codigo = {c['id']: c['codigo'] for c in crits}
    crit_sql = lambda cid: 'null' if not cid else f"(select id from public.criterios_particion where codigo = {q(codigo[cid])})"
    revisor = f"(select id from auth.users where email = {q(correo)})"
    os.makedirs(salida, exist_ok=True)

    partes = []

    # Parte 1: revisor, criterios (textos tal como estaban) y principios activos.
    p = [f"""-- Restauración Píldoras · parte 1: revisor, criterios y principios activos.
begin;
do $$ begin
  if not exists (select 1 from auth.users where email = {q(correo)}) then
    raise exception 'No existe el usuario {correo} en Supabase. Créelo en Authentication → Add user y vuelva a ejecutar.';
  end if;
end $$;
insert into public.perfiles (id, rol) select id, 'admin' from auth.users where email = {q(correo)}
on conflict (id) do update set rol = 'admin';
"""]
    for c in crits:
        p.append(f"update public.criterios_particion set titulo = {q(c['titulo'])}, fundamento = {q(c['fundamento'])}, "
                 f"explicacion = {q(c['explicacion'])}, que_hacer = {q(c['que_hacer'])}, como_reconocer = {q(c['como_reconocer'])}, "
                 f"activo = {b(c['activo'])} where codigo = {q(c['codigo'])};\n")
    p.append("insert into public.principios_activos (id, dci, sinonimos, slug, resumen, resumen_revisado_en) overriding system value values\n")
    p.append(",\n".join(
        f"({x['id']}, {q(x['dci'])}, {q(x['sinonimos'].replace('[', '{').replace(']', '}')) if x['sinonimos'] not in ('', '[]') else chr(39) + '{}' + chr(39)}, "
        f"{q(x['slug'])}, {q(x['resumen'])}, {q(x['resumen_revisado_en'])})" for x in pas))
    p.append(";\nselect setval(pg_get_serial_sequence('public.principios_activos', 'id'), (select max(id) from public.principios_activos));\ncommit;\n")
    partes.append(''.join(p))

    # Partes siguientes: fichas con sus principios, en bloques.
    por_ficha = {}
    for r in mps:
        por_ficha.setdefault(r['medicamento_id'], []).append(r)
    cols = ('id, nombre_comercial, laboratorio, registro_isp, ean, forma_farmaceutica, liberacion, recubrimiento, recubrimiento_funcional, '
            'forma_geometrica, color_hex, ranura, ranura_orientacion, grabado, veredicto, criterio_id, nota_veredicto, estado, '
            'revisado_por, revisado_en, creado_en, slug, meta_descripcion, forma_revisada, editada_en_panel')
    bloque, filas_mp = [], []

    def cerrar():
        if not bloque:
            return
        s = ["-- Restauración Píldoras · fichas.\nbegin;\nalter table public.medicamentos disable trigger medicamentos_log_veredicto;\n",
             f"insert into public.medicamentos ({cols}) overriding system value values\n", ",\n".join(bloque), ";\n"]
        if filas_mp:
            s += ["insert into public.medicamento_principios (medicamento_id, principio_activo_id, cantidad, unidad) values\n",
                  ",\n".join(filas_mp), ";\n"]
        s.append("alter table public.medicamentos enable trigger medicamentos_log_veredicto;\ncommit;\n")
        partes.append(''.join(s))
        bloque.clear()
        filas_mp.clear()

    tam = 0
    for m in meds:
        fila = (f"({m['id']}, {q(m['nombre_comercial'])}, {q(m['laboratorio'])}, {q(m['registro_isp'])}, {q(m['ean'])}, "
                f"{q(m['forma_farmaceutica'])}, {q(m['liberacion'])}, {b(m['recubrimiento'])}, {b(m['recubrimiento_funcional'])}, "
                f"{q(m['forma_geometrica'])}, {q(m['color_hex'] or '#FFFFFF')}, {q(m['ranura'])}, {n(m['ranura_orientacion']) if m['ranura_orientacion'] else 0}, "
                f"{q(m['grabado'])}, {q(m['veredicto'])}, {crit_sql(m['criterio_id'])}, {q(m['nota_veredicto'])}, {q(m['estado'])}, "
                f"{revisor if m['revisado_por'] else 'null'}, {q(m['revisado_en'])}, {q(m['creado_en'])}, {q(m['slug'])}, "
                f"{q(m['meta_descripcion'])}, {b(m['forma_revisada'])}, {b(m['editada_en_panel'])})")
        mp = [f"({r['medicamento_id']}, {r['principio_activo_id']}, {n(r['cantidad'])}, {q(r['unidad'] or 'mg')})" for r in por_ficha.get(m['id'], [])]
        bloque.append(fila)
        filas_mp.extend(mp)
        tam += len(fila) + sum(len(x) for x in mp)
        if tam > TAM_MAX:
            cerrar()
            tam = 0
    cerrar()

    # Última parte: historial, reportes y contadores.
    # Historial en bloques del mismo tamaño máximo.
    filas_h = [f"({h['id']}, {h['medicamento_id']}, {q(h['veredicto'])}, {crit_sql(h['criterio_id'])}, {q(h['nota_veredicto'])}, "
               f"{q(h['modificado_por'])}, {q(h['modificado_en'])})" for h in hist]
    while filas_h:
        lote, tam = [], 0
        while filas_h and tam < TAM_MAX:
            tam += len(filas_h[0])
            lote.append(filas_h.pop(0))
        partes.append("-- Restauración Píldoras · historial de veredictos.\nbegin;\n"
                      "insert into public.historial_veredictos (id, medicamento_id, veredicto, criterio_id, nota_veredicto, modificado_por, modificado_en) overriding system value values\n"
                      + ",\n".join(lote) + ";\ncommit;\n")
    s = ["-- Restauración Píldoras · reportes y contadores.\nbegin;\n"]
    if reps:
        s += ["insert into public.reportes (id, medicamento_slug, medicamento, mensaje, contacto, estado, creado_en) overriding system value values\n",
              ",\n".join(f"({r['id']}, {q(r['medicamento_slug'])}, {q(r['medicamento'])}, {q(r['mensaje'])}, {q(r['contacto'])}, "
                         f"{q(r['estado'])}, {q(r['creado_en'])})" for r in reps), ";\n"]
    for t in ('medicamentos', 'historial_veredictos', 'reportes'):
        s.append(f"select setval(pg_get_serial_sequence('public.{t}', 'id'), coalesce((select max(id) from public.{t}), 1));\n")
    s.append("commit;\n\n-- Comprobación: debe mostrar las mismas cantidades que el proyecto original.\n"
             "select (select count(*) from public.medicamentos) as fichas, "
             "(select count(*) from public.medicamentos where estado = 'publicado') as publicadas, "
             "(select count(*) from public.medicamentos where editada_en_panel) as editadas_en_panel, "
             "(select count(*) from public.medicamento_principios) as enlaces, "
             "(select count(*) from public.principios_activos) as principios;\n")
    partes.append(''.join(s))

    total = len(partes)
    for i, contenido in enumerate(partes, 1):
        ruta = os.path.join(salida, f'restaurar-{i}-de-{total}.sql')
        with open(ruta, 'w', encoding='utf-8') as f:
            f.write(f'-- Ejecutar en orden: parte {i} de {total}.\n' + contenido)
        print(ruta, f'{os.path.getsize(ruta) // 1024} KB')


if __name__ == '__main__':
    main()
