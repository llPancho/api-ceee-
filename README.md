# Monitoramento CEEE

Robô em Python que consulta a página de
[monitoramento de interrupções da CEEE Equatorial](https://ceee.equatorialenergia.com.br/monitoramento-de-interrupcoes/)
a cada 15 minutos e salva o resumo em JSON em um repositório do GitHub.

Projeto não oficial, sem vínculo com a CEEE Equatorial.

## Aviso sobre o acesso ao site

O site tem proteção contra acesso automatizado (Incapsula) e respondeu 403 a um
navegador automatizado comum. O `main.py` oculta do site que o navegador é
automatizado. Obtenha autorização da CEEE Equatorial e confira os termos de uso
do site antes de executar.

## Requisitos

- Windows, com [uv](https://docs.astral.sh/uv/) ou Python 3
- Token do GitHub com permissão de escrita (Contents) no repositório de destino

## Configuração

1. Copie `.env.example` para `.env` e preencha o `GITHUB_TOKEN`.
2. Preencha `GITHUB_REPO` com o repositório que recebe os dados. Sem ele, o
   destino é `llPancho/api-ceee`.
3. Para desenvolver sem acessar o site, aponte `ARQUIVO_DADOS` para um JSON local.
4. Com uma API autorizada pela CEEE, preencha `CEEE_API_URL` e, se houver,
   `CEEE_API_KEY` (enviada como `Authorization: Bearer`).

Sem `ARQUIVO_DADOS` nem `CEEE_API_URL`, o robô usa a captura pela página.

## Uso

Execute o `rodar.bat`. Na primeira vez, ele cria o ambiente e instala as
dependências. Depois, escolha entre um ciclo de teste e o modo contínuo.
Os dois modos gravam no repositório configurado em `GITHUB_REPO`.

Há também um `Dockerfile` e um `docker-compose.yml`, que lê o token do `.env`.
