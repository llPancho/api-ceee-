import base64
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv
from playwright.sync_api import Error as PlaywrightError, sync_playwright

load_dotenv()

# Evita erro ao imprimir acentos e emojis no terminal do Windows
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Fuso horário fixo de Brasília (UTC-3)
TZ_BRASILIA = timezone(timedelta(hours=-3))



# ================= CONFIGURAÇÕES =================
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
REPO = os.getenv("GITHUB_REPO") or "llPancho/api-ceee"
CAMINHO_NO_REPO = "dados/dados_ceee.json"
BRANCH = os.getenv("GITHUB_BRANCH") or "main"
URL_CEEE = "https://ceee.equatorialenergia.com.br/monitoramento-de-interrupcoes/"
INTERVALO_SEGUNDOS = 15 * 60  # 15 minutos
TIMEOUT_HTTP = 30  # segundos

# Fontes opcionais. Se as duas estiverem vazias, usa a captura pela página.
ARQUIVO_DADOS = os.getenv("ARQUIVO_DADOS")  # JSON local, para desenvolvimento
CEEE_API_URL = os.getenv("CEEE_API_URL")  # API autorizada pela CEEE
CEEE_API_KEY = os.getenv("CEEE_API_KEY")
TEST_ONCE = os.getenv("TEST_ONCE", "false").lower() in ("true", "1", "sim", "s")
# =================================================

def agora_brasilia(formato="%Y-%m-%d %H:%M:%S") -> str:
    """Retorna o timestamp atual formatado no horário de Brasília."""
    return datetime.now(TZ_BRASILIA).strftime(formato)


def salvar_ou_substituir_no_github(dados):
    if not GITHUB_TOKEN:
        raise ValueError("GITHUB_TOKEN não encontrado nas variáveis de ambiente / .env")

    url = f"https://api.github.com/repos/{REPO}/contents/{CAMINHO_NO_REPO}"
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json"
    }

    # 1. Verifica se o arquivo já existe para obter seu SHA e conteúdo atual
    res_get = requests.get(url, headers=headers, params={"ref": BRANCH}, timeout=TIMEOUT_HTTP)
    sha = None
    conteudo_novo_json = json.dumps(dados, indent=2, ensure_ascii=False)
    
    if res_get.status_code == 200:
        info_arquivo = res_get.json()
        sha = info_arquivo.get("sha")
        
        # Evita commit desnecessário se o conteúdo for idêntico
        conteudo_antigo = base64.b64decode(info_arquivo.get("content", "")).decode("utf-8")
        if conteudo_antigo.strip() == conteudo_novo_json.strip():
            print("ℹ️ Dados idênticos aos anteriores. Nenhum commit necessário.")
            return

    elif res_get.status_code != 404:
        raise RuntimeError(f"Erro ao consultar o repositório ({res_get.status_code}): {res_get.text}")

    # 2. Converte para Base64
    conteudo_base64 = base64.b64encode(conteudo_novo_json.encode("utf-8")).decode("utf-8")

    # 3. Monta o payload do commit com timestamp no horário de Brasília
    agora = agora_brasilia("%Y-%m-%d %H:%M:%S")
    payload = {
        "message": f"Atualização automática CEEE - {agora}",
        "content": conteudo_base64,
        "branch": BRANCH
    }
    if sha:
        payload["sha"] = sha

    # 4. Envia o commit via PUT
    res_put = requests.put(url, headers=headers, json=payload, timeout=TIMEOUT_HTTP)
    if res_put.status_code in [200, 201]:
        print(f" Sucesso! Commit realizado às {agora} (Horário de Brasília).")
    else:
        raise RuntimeError(f"Erro ao commitar no GitHub ({res_put.status_code}): {res_put.text}")


def extrair_dados_ceee():
    print(f"\n[{agora_brasilia('%H:%M:%S')}] Iniciando captura...")
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            args=[
                "--disable-blink-features=AutomationControlled",
                *([] if sys.platform == "win32" else ["--start-maximized"]),
                "--no-sandbox",
                "--disable-dev-shm-usage"
            ]
        )

        context = browser.new_context(
            no_viewport=True,
            locale="pt-BR",
            timezone_id="America/Sao_Paulo"  # Define também o fuso no navegador do Playwright
        )

        page = context.new_page()

        # No Windows, minimiza a janela para não atrapalhar quem está usando o PC
        if sys.platform == "win32":
            cdp = context.new_cdp_session(page)
            janela = cdp.send("Browser.getWindowForTarget")["windowId"]
            cdp.send("Browser.setWindowBounds", {
                "windowId": janela,
                "bounds": {"windowState": "minimized"}
            })
            cdp.detach()

        page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            })
        """)

        # Guarda a resposta com os dados e o status das demais, para diagnóstico
        resumos = []
        respostas = []

        def registrar_resposta(res):
            if "equatorialenergia.com.br" not in res.url:
                return
            if "api-etr/" in res.url or res.request.resource_type == "document":
                respostas.append(f"{res.status} {res.url}")
            if "api-etr/resumo" in res.url and res.status == 200:
                resumos.append(res)

        page.on("response", registrar_resposta)

        # Não usar "networkidle": analytics, mapa e reCAPTCHA podem manter a rede
        # ocupada e estourar o timeout mesmo com os dados já recebidos.
        # Também não usar expect_response em volta do goto: se o goto falhar, o
        # Playwright não encerra direito e os ciclos seguintes quebram.
        try:
            page.goto(URL_CEEE, wait_until="commit", timeout=60000)
            limite = time.monotonic() + 60
            while not resumos and time.monotonic() < limite:
                page.wait_for_timeout(250)
            if not resumos:
                raise RuntimeError("A API de resumo não respondeu com sucesso em 60s.")
            return resumos[0].json()
        except (PlaywrightError, RuntimeError) as e:
            detalhes = "\n  ".join(respostas) or "nenhuma"
            raise RuntimeError(
                f"{str(e).splitlines()[0]}\n  Respostas recebidas do site:\n  {detalhes}"
            ) from e
        finally:
            browser.close()


def obter_dados():
    """Lê os dados do arquivo local, da API autorizada ou da página, nessa ordem."""
    if ARQUIVO_DADOS:
        print(f"\n[{agora_brasilia('%H:%M:%S')}] Lendo arquivo local...")
        return json.loads(Path(ARQUIVO_DADOS).read_text(encoding="utf-8"))
    if CEEE_API_URL:
        print(f"\n[{agora_brasilia('%H:%M:%S')}] Consultando a API autorizada...")
        headers = {"Accept": "application/json"}
        if CEEE_API_KEY:
            headers["Authorization"] = f"Bearer {CEEE_API_KEY}"
        res = requests.get(CEEE_API_URL, headers=headers, timeout=TIMEOUT_HTTP)
        res.raise_for_status()
        return res.json()
    return extrair_dados_ceee()


def main():
    if TEST_ONCE:
        print("🧪 Modo de teste único ativado (executará 1 ciclo e finalizará)...")
    else:
        print(" Início do monitoramento CEEE (intervalo: 15 minutos)...")

    while True:
        try:
            dados = obter_dados()
            salvar_ou_substituir_no_github(dados)
            sucesso = True
        except Exception as e:
            sucesso = False
            print(f"❌ Ocorreu um erro no ciclo atual: {e}")
        
        if TEST_ONCE:
            if not sucesso:
                print("\n❌ Teste de ciclo único finalizado com erro.")
                sys.exit(1)
            print("\n✅ Teste de ciclo único finalizado com sucesso!")
            break

        print(" Aguardando 15 minutos para a próxima checagem...")
        time.sleep(INTERVALO_SEGUNDOS)


if __name__ == "__main__":
    main()