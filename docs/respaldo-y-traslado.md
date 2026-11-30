# Respaldo y traslado de Píldoras a otra organización

Guía para mover el proyecto a otra organización de GitHub y a otro proyecto de Supabase sin perder nada.

**Orden seguro:** primero respaldar (secciones 1 y 2), luego crear lo nuevo (secciones 3 y 4), comprobar que funciona y **recién entonces** borrar lo antiguo.

## 1. Qué hay que respaldar y dónde vive

| Qué | Dónde vive | Cómo se respalda |
|---|---|---|
| Código, documentos, SQL, historial completo | GitHub | `pildoras-repositorio.bundle` (todas las ramas e historial) y `pildoras-codigo-main.zip` |
| Fichas, principios activos, reportes, criterios | Base de datos de Supabase | Exportar a CSV (sección 2) |
| Usuario del QF | Supabase Auth | No se exporta (contraseñas cifradas). Se vuelve a crear |
| Variables de GitHub | GitHub, Settings → Variables | Anotar valores (sección 4) |
| Documento de criterios aprobado | Cuenta de Claude | Desde el documento: exportar a Word o PDF |
| Stock y planillas de revisión | Computador del QF | Guardar los Excel que ya tiene |

## 2. Respaldo de la base de datos (Supabase)

En el proyecto **actual** de Supabase, **Table Editor**. Para cada tabla de esta lista: abrirla, botón **Export** (o el menú `⋯` de la tabla) → **Export to CSV**:

1. `medicamentos`
2. `principios_activos`
3. `medicamento_principios`
4. `criterios_particion`
5. `reportes`
6. `historial_veredictos` (trazabilidad de cambios de veredicto)

Revise que cada CSV tenga todas las filas (por ejemplo, `medicamentos` unas 1.630).

Opcional, respaldo técnico completo: con la Supabase CLI instalada en un computador,
`supabase db dump --db-url "<cadena de conexión>" -f esquema.sql` y
`supabase db dump --db-url "<cadena de conexión>" --data-only -f datos.sql`
(la cadena de conexión está en Supabase → Connect).

## 3. Nuevo proyecto de Supabase

1. Crear el proyecto en la nueva organización (misma configuración que el original: Data API activa, "Automatically expose new tables" activa, RLS automática activa).
2. En el SQL Editor, ejecutar en este orden los archivos de `supabase/`:
   1. `schema_partibilidad.sql`
   2. `migracion_web_seo.sql`
   3. `migracion_criterios.sql`
   4. `migracion_carga.sql`
   5. `migracion_reportes.sql`
   6. `migracion_panel.sql`
3. Crear el usuario del QF en **Authentication → Users → Add user** (con el mismo correo usado al generar la restauración).
4. Recuperar los datos: ejecutar en orden los archivos `restaurar-1-de-N.sql` … `restaurar-N-de-N.sql`, cada uno en una consulta nueva. Se generan desde los CSV con
   `python3 scripts/respaldo/generar_restauracion.py <carpeta con los CSV> <correo del QF> <carpeta de salida>`.
   Conservan ids y slugs (las direcciones de las fichas no cambian), las ediciones del panel y el historial, y marcan al QF como administrador. La última parte muestra los totales para compararlos con el original.
5. Desactivar **Allow new users to sign up** en Authentication.
6. Copiar la **Project URL** y la **Publishable key** del proyecto nuevo.

## 4. Nuevo repositorio de GitHub

**Opción A (más simple, mientras el repositorio antiguo exista):** en la nueva organización, **github.com/new/import**, pegar la dirección del repositorio antiguo. Copia todo el historial.

**Opción B (desde el respaldo):** crear un repositorio vacío en la nueva organización y, en un computador con git:

```bash
git clone pildoras-repositorio.bundle PILDORAS
```

```bash
cd PILDORAS && git remote set-url origin https://github.com/<organización>/<repositorio>.git && git push origin --all
```

Luego, en el repositorio nuevo:

1. **Settings → Pages → Source: GitHub Actions.**
2. **Settings → Secrets and variables → Actions → Variables**:

   | Variable | Valor |
   |---|---|
   | `DATOS_FUENTE` | `supabase` |
   | `PUBLIC_SUPABASE_URL` | Project URL del Supabase nuevo |
   | `PUBLIC_SUPABASE_ANON_KEY` | Publishable key del Supabase nuevo |
   | `SITIO_URL` | `https://<organización>.github.io` (o el subdominio de Curie) |
   | `SITIO_BASE` | `/<nombre del repositorio>` (o `/` con subdominio propio) |

3. Lanzar la publicación desde **Actions → Publicar en GitHub Pages → Run workflow** y revisar el sitio y el panel (`/admin/`).

## 5. Después de comprobar que todo funciona

- Borrar el repositorio y el proyecto de Supabase antiguos.
- Si el sitio cambia de dirección, actualizar los enlaces que se hayan compartido (o usar desde ya el subdominio de Curie, que no cambia al mover el repositorio).
