// Plantilla: aplicar_marca.py la copia a src/tr4_actualizacion.rs y rellena los marcadores.
//
// El actualizador de RustDesk pregunta a api.rustdesk.com y solo acepta versiones oficiales
// firmadas por RustDesk. Aquí se cambia por el Release "tr4" del fork: un archivo de datos por
// variante (tr4-<variante>-update.json) firmado con la clave de TR4 (ed25519, el mismo formato
// que RustDesk). La versión es el número de compilación (fecha UTC del commit, AAAAMMDDhhmmss).
use crate::{
    hbbs_http::create_http_client_with_url_strict,
    update_metadata::{UpdateArtifactQuery, UpdateMetadataRequirements, VerifiedUpdateArtifact},
};
use hbb_common::{bail, log, ResultType};
use std::{io::Read, time::Duration};

const COMPILACION: u64 = __TR4_COMPILACION__;
const METADATOS: &str = "__TR4_METADATOS__";
const RELEASE: &str = "tr4";
const PREFIJO: &str = "https://github.com/tr4-repo/rustdesk/releases/download/tr4/";
const PAGINA: &str = "https://github.com/tr4-repo/rustdesk/releases/tag/tr4";
const TIEMPO: Duration = Duration::from_secs(30);
const MAXIMO: u64 = 1024 * 1024;

pub fn buscar_version_nueva() -> ResultType<()> {
    let query = crate::updater::current_update_artifact_query(false);
    let pagina = match verificar(&query)? {
        Some(_) => PAGINA.to_owned(),
        None => String::new(),
    };
    *crate::common::SOFTWARE_UPDATE_URL.lock().unwrap() = pagina;
    Ok(())
}

pub fn artefacto_verificado(query: &UpdateArtifactQuery<'_>) -> ResultType<VerifiedUpdateArtifact> {
    match verificar(query)? {
        Some(artefacto) => Ok(artefacto),
        None => bail!("No hay una versión de TR4 más nueva que {COMPILACION}"),
    }
}

fn verificar(query: &UpdateArtifactQuery<'_>) -> ResultType<Option<VerifiedUpdateArtifact>> {
    let url = format!("{PREFIJO}{METADATOS}");
    let metadatos = descargar(&url)?;
    let firma = descargar(&format!("{url}.sig"))?;
    let version = serde_json::from_slice::<serde_json::Value>(&metadatos)?
        .get("version")
        .and_then(|v| v.as_str())
        .unwrap_or_default()
        .to_owned();
    let artefacto = crate::update_metadata::verify_update_metadata(
        &metadatos,
        &firma,
        UpdateMetadataRequirements {
            expected_version: &version,
            expected_release_id: RELEASE,
            expected_artifact_url_prefix: PREFIJO,
            artifact: *query,
        },
    )?;
    let Ok(publicada) = version.parse::<u64>() else {
        bail!("Número de compilación de TR4 no válido: {version}");
    };
    log::info!("TR4: compilación instalada {COMPILACION}, publicada {publicada}");
    Ok((publicada > COMPILACION).then_some(artefacto))
}

fn descargar(url: &str) -> ResultType<Vec<u8>> {
    let client = create_http_client_with_url_strict(url)?;
    let response = client.get(url).timeout(TIEMPO).send()?;
    if !response.status().is_success() {
        bail!("No se pudo descargar {url}: {}", response.status());
    }
    let mut bytes = Vec::new();
    response.take(MAXIMO + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAXIMO {
        bail!("{url} es demasiado grande");
    }
    Ok(bytes)
}
