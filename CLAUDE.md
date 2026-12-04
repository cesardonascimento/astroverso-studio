# CLAUDE.md

Regras para desenvolver o Astroverso Studio. O contexto da instalação atual (máquina, GPU, rede) fica em
`CLAUDE.local.md`, fora do git.

## Situação

O studio é um projeto próprio, independente do Astroverso, que roda em qualquer máquina com GPU. A prova de conceito
antiga (módulo `cortes`, ponte com o Discord, n8n) fica no histórico do git.

## Objetivo

Gerar uma renda mensal extra com vídeos curtos no TikTok, Instagram e YouTube, com pouco trabalho manual e conteúdo
original feito com apoio de IA. Além da pipeline, o studio é uma suíte para levar cada conta até a monetização.

- **Nada de estratégia "de cabeça" nem fixada no código.** Metas, requisitos, fases e diretrizes de conteúdo vêm de
  pesquisas (Claude com busca na web), guardadas com fontes e data, e são refeitas quando o mercado muda.
- **Dinheiro primeiro.** O fim é a renda: seguidores e views só valem se um dia virarem dinheiro. Toda pesquisa,
  nota e caminho pesa se o público paga o esforço; um público grande que não monetiza vale pouco. O critério fica em
  `src/content/money_first.md` e entra no prompt de todos os estudos e do Crescimento.
- **Dados de fontes antes do Claude.** Para assuntos e números, a base são dados de sites, feeds e APIs (Google Trends,
  Google Notícias e o que mais houver), coletados pelo `lib/` e entregues ao Claude; ele junta, interpreta e completa
  com a busca na web. O conhecimento próprio do Claude é o último recurso e fica marcado como inferido.
- **Algoritmos (pipeline):** cada algoritmo é uma receita de vídeo, fácil de adicionar. Cortes de vídeos de
  terceiros arriscam direitos autorais e a regra de conteúdo reutilizado, que bloqueia a monetização: a prioridade
  de longo prazo são algoritmos de conteúdo original.
- **Contas:** pode haver várias contas (páginas, canais) na mesma rede. Fase, métricas e plano são de cada conta, não
  da rede.
- **Planos de crescimento:** uma análise dos estudos e das contas propõe caminhos (renda mais rápida, crescimento
  mais rápido...); o caminho escolhido vira o plano de cada conta, com fases até a monetização e marcos com números
  tirados dos requisitos da rede (verificados em fontes oficiais). As medições marcam os marcos e avançam a fase; um
  prazo vencido sugere uma revisão, que gera uma nova versão do plano.
  - **Sólido na estratégia, flexível no conteúdo:** o plano fixa rede, mercado, público-alvo, nicho, linha editorial e
    ritmo. Os assuntos de cada vídeo vêm dos estudos mais recentes, dentro do nicho, e mudam de semana a semana sem
    mexer no plano.
  - **Um nicho por conta:** uma revisão nunca troca o nicho nem o mercado. Outro nicho promissor vira sugestão de
    conta nova.
  - **Planos criativos, mas com dados:** é onde a IA mais precisa pensar. Todo plano parte dos estudos e de pesquisa
    em fontes sólidas, com precedentes de contas que deram certo no mesmo nicho e rede, citados. Nada de memória
    própria nem adivinhação: o que não tiver fonte fica marcado como inferido.
  - **Estratégias de vídeo:** o plano lê o catálogo do momento e recomenda estratégias pelo nome. Uma estratégia
    criada depois entra na próxima revisão.
- **Mercados-alvo:** cada conta mira um ou mais países, e todas as pesquisas são feitas para eles. Há dois níveis:
  tendências mundiais (que mercado escolher) e nacionais (o que fazer no país escolhido). A elegibilidade depende de
  onde o criador mora e de onde a conta está registrada; o ganho por mil views depende do país do público. Nunca usar
  VPN nem registro falso de país.
- **Por ora:** pesquisas só quando o usuário pede; o vídeo-fonte já está no idioma do mercado (tradução e dublagem
  ficam para um algoritmo futuro); métricas digitadas à mão, e depois lidas das contas conectadas para um painel de
  crescimento que ajusta as estratégias.

## Arquitetura decidida

- **Guarda-chuva:** um repositório com as peças num `compose.yaml`: o app (`src/`), o S3 (versitygw gravando numa
  pasta do disco), o banco (Postgres), o backup e as ferramentas (`tools/<capacidade>/`). Sobem juntas, numa máquina
  só.
- **App = monolito modular; ferramentas = containers.** O app tem as regras do studio, as telas, a fila, o banco, o
  S3 e o Claude, e decide o que fazer e em que ordem. Nada de quebrar o app em containers por feature ou por rede
  social: as APIs oficiais das redes (YouTube Data API e, depois, postar e ler métricas) ficam no app, em `lib/`.
- **Quando algo vira ferramenta (container):** só com dependências pesadas ou conflitantes (CUDA, torch,
  onnxruntime), uso da GPU, ritmo próprio de atualização (yt-dlp) ou risco de travar ou vazar memória. O resto é um
  cliente em `lib/`.
- **Ferramenta é uma capacidade, sem lógica do studio:** leva o nome da capacidade (`transcribe`, `cutout`, `video`,
  `download`, `segment`, `imagegen`), não da biblioteca, e pode hospedar vários modelos da mesma pilha. Não acessa o banco nem o
  S3, só o volume de trabalho. A lógica de uso (que quadros recortar, que máscara descartar) fica no app. Cada uma
  tem o seu `Containerfile` e os seus testes; uma nova parte de uma cópia do esqueleto de outra (`KeepModel`,
  `/health`, `/release`), sem código compartilhado entre elas.
- **Contrato único:** toda ferramenta responde `GET /health` (`ready`, `tool`, `model`, `device`, `precision`,
  `reason`, `gpu`) e `POST /release` (solta a memória), na rede interna do compose, sem porta no host. Vídeo vai
  pelo caminho no volume de trabalho; o que é pequeno (imagem, áudio) vai no pedido.
- **Catálogo e vez da GPU:** o app enxerga as ferramentas pela lista `tools()` em `dependencies.py` (nome, rótulo,
  endereço, se usa GPU). Os clientes ficam em `src/app/ai/` (IA) ou `src/app/lib/` (o resto), e nenhum módulo chama
  HTTP direto. Antes de usar uma ferramenta de GPU, o cliente pede a vez (`TakeGpu`), que manda as outras de GPU
  soltarem o modelo: só um modelo por vez na placa. As Configurações mostram uma linha por ferramenta do catálogo.
- **Monolito:** FastAPI com views Jinja2 renderizadas no servidor, Tabler + htmx + Alpine.js versionados em
  `static/vendor/`. Sem Node e sem build.
- **Sempre Postgres + S3**, mesmo numa máquina só. Não existe modo SQLite nem armazenamento local.
- **Uma instância só:** um app, um banco e um S3 por instalação. Nada de várias máquinas dividindo os mesmos dados.
- **Backups:** o serviço `backup` do compose faz o dump diário do banco em `BACKUP_DIR`. O app só lê a pasta (montada
  sem escrita) para mostrar o último nas Configurações.
- **Arquivos:** o trabalho (download, transcrição, render) acontece em `WORK_DIR`, local; os resultados sobem para o
  S3. Player e download passam pelo app, que lê do S3.
- **Conteúdo em `.md`, versionado:** prompts, redes, estratégias e presets de legenda ficam em `src/content/`. O
  banco guarda o estado das gerações, versões de roteiro, eventos, custos e as Configurações da tela.
- **Acervo:** material reutilizável (memes, imagens, músicas) em pastas no S3, alimentado à mão ou pelos algoritmos. O que for baixado da internet vai para o
  acervo, para não buscar de novo. Bancos de mídia livres (Pexels, Pixabay...) entram como cadastro de dados nas
  Configurações, sem código por banco: URL de busca, chave e o mapeamento dos campos da resposta.
- **Fluxo:** algoritmo (hoje só o corte de vídeo do YouTube) → redes de destino, cada uma com uma estratégia (ou
  Auto) → geração → aprovação/edição do roteiro → resultado, baixado pela página.
- **Tudo local:** os dados ficam no banco e no S3 desta máquina. O WebDAV serve só para a cópia de segurança de uma
  via do S3; nada é lido de lá.
- **Instalação:** `./studio install` (`scripts/install.sh`) em Fedora, Debian/Ubuntu e WSL2: instala o
  motor e o toolkit da NVIDIA, cria o `.env`, testa a GPU num container e sobe tudo. O S3 fica sempre num disco
  Linux; o banco, num volume. Sem Windows nativo. No WSL2, o motor roda dentro da distro, como em qualquer Linux:
  nunca o Docker Desktop do Windows.
- **Docker como comando:** o `./studio` só chama `docker` e `docker compose`; o Podman funciona pelo `podman-docker`.
- **IA escolhida pelo hardware:** o Whisper (faster-whisper com CUDA) e o recorte ficam em `auto` e escolhem modelo,
  dispositivo e precisão pelo que o container enxerga (`lib/hardware`: VRAM livre, compute capability, RAM livre,
  núcleos). As tabelas ficam nas ferramentas, em `tools/transcribe/transcribe_service/resolve_model.py` e
  `tools/cutout/cutout_service/resolve_model.py`, com a
  fonte de cada número no README (o que não tem fonte fica marcado como inferido). A GPU entra pelo
  `compose.gpu.yaml`.
- **Sem GPU, sem fallback:** o que roda com modelo local na GPU não ganha um caminho alternativo (CPU ou API) só para
  funcionar em máquinas sem placa. Sem GPU, a feature (ou o pedaço dela) fica desligada e a tela diz por quê. A exceção
  é a CPU que já dá um resultado bom (como o recorte). Cada feature declara as ferramentas de que precisa em
  `services/tools/features.py`; o app confere na subida e só de novo num `./studio restart`.
- **A melhor ferramenta para cada tarefa:** modelo local na GPU, CPU ou API de terceiros. Uma API barata pode ser o
  caminho principal quando entrega mais que o modelo local; o custo de cada chamada entra nos custos, como o do Claude.
  A escolha de cada tarefa está em `docs/estudos/hardware-e-custos.md`.
  "GPU compatível" é uma NVIDIA que roda os modelos usados; o modelo e a precisão são escolhidos pela VRAM detectada,
  como no Whisper e no recorte.
- **Estudos de desenvolvimento** (pesquisas que embasam um plano de features) ficam em `docs/estudos/`, versionados.
- **Só a API da Anthropic** para o Claude.
- **Todo serviço pago entra nas despesas:** cada chamada grava o custo em `llm_calls` (com o modelo), e o serviço
  ganha uma linha em `PAID_SERVICES` (`services/costs/paid_services.py`), que o card de despesas do Dashboard e o
  teto usam. Na interface, o nome é "despesas".

## Camadas do app

| Pasta | O que vai nela |
|---|---|
| `models/` | Tabelas (SQLAlchemy). Só dados |
| `controllers/` | Rotas por área: recebem a requisição, chamam um service, renderizam uma view |
| `views/` | Templates Jinja2: páginas e partials do htmx |
| `services/<domínio>/` | Só as regras de negócio do studio. Uma classe por feature |
| `algorithms/<nome>/` | Um algoritmo de geração e suas etapas, uma classe por etapa |
| `worker/` | Fila: reserva o próximo job, roda a etapa, trata falhas e novas tentativas |
| `ai/<capacidade>/` | Tudo que é IA: o Claude e os clientes das ferramentas de IA (transcrição, recorte...) |
| `lib/<serviço>/` | Integração com tudo que é de fora e não é IA: banco (sessão, engine), S3, YouTube, FFmpeg, WebDAV, TikTok, o catálogo de ferramentas (`lib/tools`) |
| `content/` | Os `.md` versionados |
| `dependencies.py` | Monta as peças de `lib/` e `ai/` com as configurações |

## Regras de código

- Uma classe por feature, com um único método público (`execute`). Nada de classes com várias funções públicas.
- Controllers não têm regra de negócio. Services não falam com o mundo de fora direto: usam `lib/` e `ai/`.
- `lib/` e `ai/` não conhecem services nem models: recebem parâmetros e devolvem resultados, para serem reutilizados.
- O Claude fica em `ai/claude`, não em `lib/`. O banco e o S3 ficam em `lib/`, não em `services/`.
- Clean code e **nenhum comentário no código**. Nomes claros no lugar de comentários; armadilhas vão para a seção
  Armadilhas deste arquivo.

## Interface

- **Título e subtítulo:** toda página tem título e subtítulo (`block subtitle` do `layout.html`, o `page-subtitle` do
  Tabler): uma frase curta dizendo para que serve a página.
- **Breadcrumb:** toda página tem o caminho desde o Dashboard, com o macro `breadcrumb` de `views/macros.html` no
  `block breadcrumb` do `layout.html`. Recebe pares `(rótulo, link)`; o último é a página atual.
- **Botões de ação:** no fim de um formulário ou etapa, os botões ficam à direita, com o de confirmar por último
  (mais à direita) e o de voltar ou cancelar à esquerda dele. Numa tela com coluna lateral (parâmetros, dados), eles
  ficam no fim da coluna do formulário principal, alinhados à direita dela.
  Nada vem depois do botão de salvar de uma página: blocos extras (listas, avisos, outras seções) ficam acima do
  formulário.
- **Respiro:** espaçamento generoso entre e dentro dos componentes. Não encavalar muitos itens na mesma linha: o que
  não cabe com folga vai para uma linha abaixo.
- **Primeira vista enxuta:** só o mais relevante aparece de cara. Blocos grandes de informação (tabelas, listas,
  textos longos) ficam recolhidos e abrem no clique (`<details>`).
- **Seleção de países:** sempre o macro `combobox` de `views/macros.html` (selecionados com bandeira, nome, sigla e
  botão de remover; busca embaixo para adicionar). `single=true` para um país só.
- **Bandeiras e logos:** todo país mostra a bandeira (filtro `flag`) e toda rede social mostra a logo, à esquerda
  do nome, em títulos de card, listas de seleção e qualquer componente que os apresente.

## Configurações: `.env` × tela

- **`.env`:** só o que a máquina precisa para subir e o que depende dela: login,
  `SECRET_KEY`, banco, S3, pastas e Whisper (hardware). `src/app/config.py` é o único lugar que lê o ambiente.
- **Tela de Configurações (banco):** tokens de redes sociais, chaves de APIs, contas (WebDAV), modelos, idioma,
  país do criador e acervo. Um campo novo entra no catálogo de
  `services/settings/catalog.py` e no `StudioSettings`; o código lê com `studio_settings()`.
- O `.env.example` lista **todas** as variáveis do `.env` (app, banco e S3). Um teste quebra se faltar alguma.
- Valores padrão não sensíveis ficam preenchidos; senhas usam `toBeModified`.

## Documentação

- **README.md**, em três seções:
  - **O que é:** cada feature e cada algoritmo, em título + descrição curta.
  - **Como usar:** instalação e configuração exatas.
  - **Como desenvolver:** cada camada em título + explicação.
- Todo algoritmo novo entra no README.
- Só o que é importante e relevante para o desenvolvimento. Nada de texto de enchimento.
- Armadilhas vão aqui no `CLAUDE.md`, não no código.

## Como trabalhar

- Responder sempre em **português do Brasil**, de forma direta.
- **Micro commits.** Um pedaço pequeno por vez: primeiro descrever a arquitetura daquele pedaço e esperar a
  aprovação do usuário, depois implementar. Depois de aprovado, fazer commit e push sem perguntar. Mensagens em
  português, terminando com a linha `Co-Authored-By` da sessão.
- Preferir o caminho simples e remover etapas desnecessárias.
- O README é atualizado no mesmo commit de qualquer mudança no que ele descreve.

## Nada pessoal no código nem na documentação

- Domínio, IPs, nomes de máquinas, contas, e-mails, tokens e IDs **não podem aparecer** no código, nos testes, nos
  READMEs, nas mensagens de commit nem neste arquivo, nem como exemplo. Vão no `.env` (fora do git).
- Exemplos usam marcadores: `<seu-domínio>`, `<domínio>`, `<ip>`.
- Antes de cada commit, conferir com `git grep` os valores do `CLAUDE.local.md`.

## Regras de segurança ao testar

- A máquina atual também roda o Astroverso: **nunca mexer em containers, redes, unidades ou pastas
  `astroverso-server*`, `astroverso-dotfiles*` e `astroverso-devenv`, nem em `~/.astroverso`**. O studio é
  `astroverso-studio*`: os containers `astroverso-studio`, `astroverso-studio-db`, `astroverso-studio-s3`,
  `astroverso-studio-backup` e um por ferramenta (`astroverso-studio-<capacidade>`), as imagens de teste
  `astroverso-studio-test` e `astroverso-studio-<capacidade>-test` e a rede e os volumes do compose. Testes usam nomes `claude-teste-*`, outra rede e outras
  portas, e removem tudo no fim.
- `sudo` não funciona na sessão do Claude (sem TTY): comandos com `sudo` o usuário roda num terminal (`! <comando>`).
- Não pedir nem aceitar segredos (tokens, senhas, chave da API) no chat: eles entram pela tela de Configurações
  (ou pelo `.env`, os da máquina).
- Os testes nunca chamam o Claude de verdade: o `conftest` troca a chave da Anthropic por uma falsa.

## Integração opcional com o Astroverso (nunca dependência)

- Endereço `studio.<domínio>` com cadeado: cadastrar como endereço manual no app `network` do Astroverso.
- Avisos no Discord: a API v1 do bot do Astroverso aceita projetos de fora como clientes.
- Futuro app `ia` do Astroverso (ollama, whisper...): o studio pode usar a API dele pela rede como opção, mantendo o
  whisper próprio para funcionar sozinho.

## Armadilhas

- O `./studio` não adivinha a GPU: usa o `STUDIO_GPU` que o instalador gravou depois de rodar um container de teste.
  Trocou a placa ou instalou o driver depois, rode `./studio install` de novo.
- Num teste do instalador, troque o `docker` por um falso no `PATH` e confira (`command -v docker`) antes de rodar:
  o `compose.yaml` tem nome de projeto e de containers fixos, então um `docker compose up` de verdade numa cópia do
  repositório mexe nos containers reais.
- No Podman, a GPU chega pelo CDI (`/var/run/cdi/nvidia.yaml`), refeito pelo `nvidia-cdi-refresh` do toolkit no boot
  e na troca de driver (no WSL2, desde a 1.19.1). Sem o CDI, o `compose.gpu.yaml` impede o container de subir. O
  instalador apaga o `/etc/cdi/nvidia.yaml` das versões antigas, que ficaria velho quando o driver mudasse.
- O WSL2 precisa do systemd (`systemd=true` no `/etc/wsl.conf`): o Docker Engine, o `podman-restart`, o linger e o
  `nvidia-cdi-refresh` dependem dele. E o Windows não liga a distro no boot nem a mantém ligada sozinho: sem uma tarefa
  agendada e o `vmIdleTimeout=-1`, o studio fica parado até alguém abrir a distro.
- As bibliotecas CUDA vêm do pip (`nvidia-cublas-cu12`, `nvidia-cudnn-cu12`) e são achadas pelo `LD_LIBRARY_PATH` do
  `Containerfile` de cada ferramenta. Trocar a versão do Python da imagem exige atualizar esse
  caminho.
- SELinux: pastas do repositório montadas em containers usam `:z` (compartilhado). `:Z` dá um rótulo exclusivo e tira
  o acesso dos outros containers que montam a mesma pasta (aconteceu com o banco de teste).
- Estratégias editadas pelo site gravam em `src/content/`: a mudança só fica salva de verdade depois do commit.
- O banco e o S3 não publicam portas no host: os testes rodam num container na rede do compose
  (`astroverso-studio_default`, o mesmo nome no Docker e no Podman) e usam `db` e `s3` direto.
- `docker compose` no Podman chama o `podman-compose`, que avisa isso a cada comando: o `./studio` desliga o aviso com
  `PODMAN_COMPOSE_WARNING_LOGS=false`.
- `podman-compose up --build` não recria um container que já existe com a mesma configuração: use
  `--force-recreate` para pegar a imagem nova.
- O faster-whisper 1.2.1 quebra com o PyAV 19 (`metadata_errors`): o `av` fica fixado abaixo da 19 em
  `tools/transcribe/requirements.txt` até sair uma versão nova do faster-whisper.
- No FastAPI, o código depois do `yield` de uma dependência roda, por padrão, depois que a resposta já saiu. A sessão
  do banco usa `DatabaseSession` (`scope="function"`) para gravar antes do redirecionamento; sem isso, a página
  seguinte não acha o que acabou de ser criado.
- Na legenda automática do YouTube, as palavras são coladas (o fim de uma é o início da próxima). Qualquer folga
  depois da última palavra de um trecho pega o começo da seguinte ("e aí"): o `SnapSegments` limita a folga às
  palavras vizinhas.
- O SQLAlchemy não percebe mudanças dentro de uma coluna JSONB (`plan.phases[0]["x"] = ...`). Copie com
  `copy.deepcopy`, mude a cópia e atribua de volta (`plan.phases = phases`), como fazem os services de `growth`.
- O banco fica num volume nomeado (`db_data`), não numa pasta: o Postgres recusa uma pasta de dados com dono errado
  ou permissão maior que `0750`, e um volume evita isso em qualquer sistema.
- As rotinas (backup, cópia do S3) não usam horário fixo: o servidor pode ficar desligado por dias. Elas comparam a
  idade da última rodada boa e rodam quando passou do prazo. Nada de cron.
- Com o Docker rootful, o que o S3 e o backup gravam fica com dono `root` no host. No Podman rootless, fica com o seu
  usuário.
- Na cópia do S3, um marcador de pasta (`chave/`) que saiu do S3 só é apagado do WebDAV se não sobrou nenhum arquivo
  com aquele prefixo: apagar uma pasta no WebDAV apaga tudo dentro.
- O S3 e o banco não funcionam em NTFS/exFAT (`/mnt/<letra>` no WSL2): o Postgres precisa de dono e permissões de
  Linux, e o versitygw grava os metadados em xattr.
- Os segredos das Configurações ficam cifrados com o `SECRET_KEY`. Se ele
  mudar, o que foi cifrado com o antigo é ignorado (com um aviso no log) e precisa ser digitado de novo.
- Na subida, o app copia do `.env` para o banco as configurações que ainda não estão lá (instalações antigas). Uma
  vez no banco, mudar a linha no `.env` não tem efeito: o valor vale pela tela.
- A escolha do modelo de cada ferramenta (`whisper_choice`, `cutout_choice`) fica em cache
  (`lru_cache`): medida de novo a cada pedido, a VRAM ocupada pelo próprio modelo carregado faria escolher outro e
  carregar um segundo modelo.
- Um `onnxruntime` de CPU puxado por alguma dependência ocupa o mesmo módulo do `onnxruntime-gpu` e tira o CUDA do
  recorte. O `Containerfile` do `cutout` desinstala o de CPU e reinstala o de GPU, e o build confere o
  `CUDAExecutionProvider`. Na ferramenta `transcribe`, o de CPU fica (o faster-whisper só usa para o VAD).
- O Nunchaku 1.2.0 (ferramenta `imagegen`) vem compilado para CUDA 13 e quebra com o diffusers 0.39 (`QwenEmbedRope`):
  o torch vem do índice `cu130` e o diffusers fica fixado na 0.36. No WSL2, um pico acima da VRAM não dá erro: a CUDA
  transborda para a memória compartilhada do Windows e tudo fica lento (o offload do modelo inteiro chegou a 22 GB
  numa placa de 12). Por isso a edição usa o offload sequencial com um bloco do transformer na GPU.
- O `onnxruntime-gpu` fica abaixo da 1.27: as versões novas usam CUDA 13, e as bibliotecas CUDA do serviço `cutout`
  (do pip) são as 12.
- O BiRefNet na CPU usa muita RAM: o arena de memória do `onnxruntime` dobra o pico (13 GB contra 7 GB), por isso
  fica desligado na CPU. A tabela de memória de cada modelo está em `tools/cutout/cutout_service/resolve_model.py`.
- Na GPU, o `onnxruntime` reserva toda a VRAM que consegue e não devolve: o `birefnet-portrait` ocupou 9,2 GB numa
  RTX 5070 (com um teto de 4 GB, falha), e nem a estratégia de arena nem o espaço do cuDNN mudam isso. Por isso os
  ferramentas não dividem a placa: antes de chamar uma, o app pede às outras de GPU que soltem o modelo (`TakeGpu`,
  com o `/release` de cada uma). Uma ferramenta nova de GPU só precisa entrar em `tools()`, com `uses_gpu=True`.
- O FFmpeg do app roda na ferramenta `video` (`lib/ffmpeg/runner.py`): o `main.py` troca o executor local pelo da
  ferramenta na subida. Os testes não passam pela subida e usam o FFmpeg local da imagem de teste. A ferramenta só
  enxerga `/data/work`: um arquivo fora do volume de trabalho é recusado. As legendas (ASS) usam as fontes instaladas
  na ferramenta: uma fonte nova num preset de legenda precisa entrar no `Containerfile` dela.
- O cache do build guardaria o yt-dlp velho para sempre (o `requirements.txt` não muda): o `./studio update` passa
  `YTDLP_REFRESH` com a data, que invalida a camada do pip da ferramenta `download` uma vez por dia. Um download que
  quebrou de repente costuma ser o YouTube mudando: rode `./studio update`.
- O cache de prompt do Claude é por prefixo: qualquer byte diferente no prompt de sistema (data, id, número do
  pedido) faz cada chamada gravar de novo, a 1,25x. O que varia vai na mensagem do usuário. Confira em `llm_calls`
  se `cache_read_tokens` sobe nas chamadas seguidas da mesma etapa.
- O worker tem duas filas (`ClaimJob(session, lane)`): `main` (gerações, thumbs, acervo, tudo que usa ferramenta) e
  `research` (estudos, Crescimento e planos, só Claude). Um job de pesquisa pela Batch API pode esperar horas sem
  travar a GPU; por isso a fila `research` tem lease de 26 h. Na subida, todo job RUNNING volta para a fila
  (`ReleaseInterruptedJobs`): com uma instância só, nenhum pode estar rodando de verdade. Uma Batch em andamento
  num reinício é perdida e pedida de novo.
- A Batch API não aceita `stream`, `speed`, `fallbacks` nem `max_tokens: 0`; na Batch, o `GenerateStructured` manda
  o pedido sem o desvio de recusa. Uma continuação (`pause_turn`) vai como dicionário (`model_dump`), não como os
  objetos do SDK.
- O teto mensal é conferido antes de cada chamada ao Claude (o `guard` do `GenerateStructured`, montado em
  `dependencies.py`). Um `GenerateStructured` novo precisa receber `guard=spending_guard`, senão escapa do teto. O
  job barrado volta para a fila em 30 minutos sem gastar tentativa (`HoldWaitingJob`, em todos os `run_*_job.py`).
- O NVENC precisa de `NVIDIA_DRIVER_CAPABILITIES` com `video` (no `compose.gpu.yaml`, só no serviço `video`): só com
  `compute,utility`, o `h264_nvenc` não acha a `libnvidia-encode`. O `/health` da ferramenta testa um encode curto e
  diz `device: nvenc` ou `cpu`; o render usa o NVENC só quando ele respondeu na subida (`ResolveEncoder`). O
  codificador é um circuito à parte na placa e ocupa pouca VRAM, por isso a ferramenta `video` não pede a vez da
  GPU.
- As ferramentas de GPU escolhem o modelo pela VRAM **total** da placa, não pela livre: medir a livre com um jogo
  aberto escolheria um modelo pior, e a escolha fica em cache. Antes de carregar, o `KeepModel` confere a VRAM livre
  (`ensure_room`); sem espaço, ou num OOM da CUDA, a ferramenta responde 409 e solta o modelo. O app transforma o 409
  em `GpuBusy`, e o job volta para a fila em 5 minutos sem gastar tentativa (`HoldWaitingJob`). Nunca troca de
  modelo nem força a carga (decisão do usuário).
- Uma etapa que usa uma ferramenta de GPU declara `tool = "<capacidade>"` na classe (`Step`, `ThumbnailStep`); um
  passo fora dos algoritmos declara a sua ao lado da constante do passo e entra no `worker/gpu_steps.py`. Sem a
  declaração, o worker não agrupa a etapa com as outras da mesma ferramenta.
- Fila de criação: um pedido novo nasce com o primeiro job em `HELD`, que o `ClaimJob` ignora. Só os passos
  seguintes nascem `QUEUED`. Um pedido criado por código (automação, testes) usa `hold=False` por padrão e já sai
  urgente; os formulários pedem `hold=True`, a menos que o usuário clique em Urgente. O `urgent` passa de um job para
  o seguinte (`AdvanceFlow`, `RunThumbnailJob`). A pausa vale para as duas filas do worker.
- Numa ferramenta com torch, soltar o modelo não devolve a VRAM: o alocador da CUDA guarda o espaço em cache (o
  `segment` segurava 3,5 GB sem modelo nenhum, e o recorte de pessoas ficava sem espaço). O `ModelSlot.empty` chama
  `torch.cuda.empty_cache()` depois do `gc.collect()`; uma ferramenta nova com torch copia isso.
- O Florence-2 (ferramenta `segment`) sempre aponta uma caixa, mesmo para um objeto que não está na imagem: pedir
  "elephant" numa foto de celular devolve o celular. O 404 só sai quando a máscara fica minúscula. Por isso o recorte
  só roda na imagem que o acervo achou pela busca do mesmo objeto, e quem confere o resultado é o juiz da thumb.
- Os testes do app rodam na rede do compose e alcançariam as ferramentas de verdade: o `conftest` troca a lista de
  estados das Configurações por uma vazia, e os testes das ferramentas usam transportes HTTP falsos. A fixture
  `tools_ready` marca como prontas só as ferramentas que as features exigem: as opcionais (`segment`, `imagegen`)
  ficam fora, senão um teste de thumb chama a GPU de verdade (aconteceu: o teste levou mais de 10 minutos).
- Placas novas (Blackwell, compute capability 12.0) não têm código pronto em parte das bibliotecas CUDA: a CUDA
  compila na primeira vez e guarda em `CUDA_CACHE_PATH`. Fora do volume dos modelos, isso se perdia a cada
  recriação do container.
- O `import rembg` leva quase 30 s num container novo: o `pymatting` compila funções com o numba no primeiro
  import. O `Containerfile` do `cutout` importa o `rembg` no build, para o cache ficar na imagem.
- No WSL2 em NAT, uma porta publicada só chega no `localhost` do Windows. Para a rede, o Windows precisa de um
  `netsh interface portproxy` do IP da rede (nunca `0.0.0.0`, que disputa a porta com o repasse do WSL) para
  `127.0.0.1`, mais uma regra de entrada no firewall.

## Temporário: roteiro na máquina definitiva (03/12/2026)

Seção provisória. A migração terminou (banco e acervo restaurados, gerações e thumbs antigas apagadas). Apagar cada
item quando ele for resolvido, e a seção inteira quando esvaziar.

### Como o trabalho vinha sendo feito

- Depois de cada commit e push: `./studio update` e `./studio status` até o `/health` responder 200, sem perguntar.
- Pode haver outra sessão do Claude no mesmo checkout: commitar só os próprios arquivos (`git add <caminhos>`, nunca
  `commit -am` nem `add -A`), e não rodar `./studio update` nem criar migração com mudanças alheias não commitadas.

### Roteiro deste ciclo (aprovado pelo usuário)

Objetivo: arrumar a base para a GPU, gastar menos com APIs e chegar a thumbs no nível dos grandes canais. Cada passo é
descrito e aprovado antes de implementar. Os detalhes estão em `docs/estudos/hardware-e-custos.md` e
`docs/estudos/thumbs-dos-grandes-canais.md`.

- **Decisão do usuário:** app como monolito modular e uma ferramenta por container, por capacidade (ver Arquitetura
  decidida).
- **Decisão do usuário:** só modelos de licença livre (Apache 2.0 e afins); nada de FLUX nem outros não comerciais.
- **Decisão do usuário:** o studio tem prioridade sobre um jogo aberto. Sem VRAM livre, o job espera na fila e tenta
  de novo; nunca troca para um modelo pior nem força a carga. As gerações devem rodar à noite, com o PC ocioso.

Todos os passos do roteiro foram implementados (04/12/2026); falta a revisão do usuário.

### A validar com uso real

- Teste de voz: a escolha entre o Qwen3-TTS e a ElevenLabs é pelo ouvido do usuário (a chave e a voz da ElevenLabs
  entram pelas Configurações).
- Banco de rostos e aprendizado com o teste A/B: testados só com o Claude falso.

- Estudo de nicho (aba Categorias, modos "Escolher" e "Achar os melhores"), o critério "dinheiro primeiro" e o
  "Se paga em" dos caminhos só foram testados com o Claude falso: o primeiro estudo e a primeira análise de
  Crescimento de verdade servem de conferência.

### Ideias adiadas (retomar só quando o usuário puxar)

- **Links afiliados sem canal ainda:** Shopee Afiliados não pede seguidores; Amazon Associados exige 3 vendas em 180
  dias; TikTok Shop pede cerca de 1 mil seguidores; Mercado Livre, 10 mil (levantamento de blogs de 2026, confirmar
  nas páginas oficiais). Ideia: uma conta de nicho de achadinhos e um algoritmo de vídeo de produto com conteúdo
  original. Fazer como uma pesquisa formal, com fontes.
- **Tela para mover uma subcategoria de grupo ou renomear categorias** (hoje só pela migração ou pelo banco).
- **Revisão antes de publicar:** um módulo em que o Claude confere roteiro, thumb e música contra as regras de cada
  rede (conteúdo não autêntico ou repetitivo, direitos autorais, rótulo de IA, pessoas e marcas, temas sensíveis) e
  aponta os riscos. Junto, um registro da licença e da origem de cada item do acervo.
