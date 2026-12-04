# Estudo: tirar o máximo do hardware com pouco gasto em APIs

Feito em 03/12/2026. Objetivo: decidir, para cada tarefa do studio, onde ela roda melhor (Claude, modelo local na GPU,
CPU ou API barata de terceiros) para gerar conteúdo de qualidade sem gastar centenas de dólares por mês, e desenhar a
tela que reúne todos os modelos e parâmetros num lugar só.

O studio continua agnóstico ao hardware (escolhe modelo e precisão pelo que detecta). O perfil-alvo deste estudo é o
da máquina definitiva: NVIDIA da série 50 (Blackwell) com 12 GB, CPU de 12 núcleos e 96 GB de RAM.

## Método

- **Custos reais:** as 90 chamadas ao Claude gravadas em `llm_calls` entre 30/11 e 03/12/2026 (testes de estudos,
  Crescimento, cortes, thumbs e acervo), somadas por etapa e modelo.
- **Preços:** página oficial de preços da Anthropic e páginas de preço ou comparadores das outras APIs (data de cada
  um nas fontes). Número sem fonte fica marcado como inferido.
- **Modelos locais:** cartões dos modelos e testes publicados. Nenhum número de velocidade foi medido na placa-alvo:
  todos ficam "a medir" até a máquina definitiva.

## O que o studio gasta hoje

| Etapa | Modelo | Chamadas | Entrada média | Saída média | Custo médio |
|---|---|---|---|---|---|
| Corte (`corte.initial`) | Opus 5.5 | 1 | 18,3 mil | 1,9 mil | US$ 0,112 |
| Thumb: análise com imagens (`analyze`) | Opus 5.5 | 3 | 16,1 mil | 1,8 mil | US$ 0,100 |
| Thumb: escolha (`pick`) | Opus 5.5 | 3 | 2,6 mil | 0,3 mil | US$ 0,016 |
| Ficha do acervo (`acervo.describe`) | Haiku 5.5 | 6 | 3,1 mil | — | US$ 0,0004 |
| Precedentes do Crescimento | Opus 5.5 | 3 | 220,7 mil | 10,2 mil | US$ 1,206 |
| Caminhos do Crescimento | Opus 5.5 | 3 | 17,7 mil | 7,8 mil | US$ 0,227 |
| Estudos (tópicos, países, nicho, redes) | Sonnet 5.5 | ~60 | 10 a 106 mil | 1,3 a 4,9 mil | US$ 0,05 a 0,27 |

- **Por vídeo:** corte + thumb ≈ **US$ 0,23** no Opus.
- **O mais caro** é o que lê a web: os precedentes do Crescimento levam 220 mil tokens de entrada por causa dos
  resultados de busca (12 buscas por chamada).
- **Nada usa cache de prompt nem a Batch API** (não há `cache_control` nem `batches` no código), e as thumbs mandam
  imagens em base64 para o Claude.

## Preços que pesam nas decisões

Claude (oficial, por milhão de tokens):

| Modelo | Entrada | Saída | Leitura de cache | Batch (entrada/saída) |
|---|---|---|---|---|
| Opus 5.5 | US$ 4 | US$ 20 | US$ 0,20 (0,05x) | US$ 2 / 10 |
| Sonnet 5.5 | US$ 2 | US$ 10 | US$ 0,10 (0,05x) | US$ 1 / 5 |
| Haiku 5.5 (até 100 mil tokens) | US$ 0,10 | US$ 0,50 | US$ 0,01 (0,1x) | US$ 0,05 / 0,25 |
| Fable 5.2 | US$ 8 | US$ 40 | US$ 0,20 (0,025x) | US$ 4 / 20 |

- Escrita de cache: 1,25x a entrada (5 minutos) ou 2x (1 hora). Com 5 minutos, compensa a partir da primeira leitura.
- Batch: metade do preço, resultado assíncrono. Soma com o desconto do cache.
- Busca na web: US$ 10 por mil buscas, mais os tokens dos resultados. Leitura de página (web fetch): só os tokens.
- Imagem: um quadro 1920x1080 custa 2.691 tokens nos modelos atuais (alta resolução, até 2.576 px). Reduzido para
  1000x1000, custa 1.296. Mandar imagens menores corta o custo pela metade sem perder o que o juiz precisa ver.

APIs de terceiros (comparadores, set. a nov./2026; conferir na página de cada uma antes de usar):

| Tarefa | Opção | Preço |
|---|---|---|
| Edição de imagem | Qwen-Image-Edit-2511 no fal | ~US$ 0,037 por imagem |
| Geração de imagem | FLUX.2 [dev] no fal / FLUX.2 [pro] | US$ 0,012 / 0,03 por megapixel |
| Transcrição | Groq Whisper large-v3-turbo | US$ 0,04 por hora de áudio |
| Transcrição | OpenAI gpt-4o-mini-transcribe / Deepgram | US$ 0,003 / 0,0043 por minuto |
| Voz (TTS) | ElevenLabs Flash/Turbo / v3 | US$ 0,04 / 0,08 por mil caracteres |
| Voz (TTS) | OpenAI tts-1 / Google Chirp 3 HD | US$ 0,015 / 0,030 por mil caracteres |

Energia local: a tarifa residencial B1 de referência da Aneel deve chegar a R$ 851/MWh sem tributos em dez./2026; com
tributos, algo perto de R$ 1,00 a 1,10 por kWh (inferido). Com o PC em carga (~400 W, inferido), um minuto de GPU custa
cerca de R$ 0,007.

## Decisão por tarefa

| Tarefa | Onde roda | Por quê |
|---|---|---|
| Transcrição | **GPU local** (Whisper large-v3, como hoje) | Custo de energia desprezível; já entrega os tempos por palavra. O Groq custaria ~US$ 0,007 por vídeo de 10 min, também desprezível, mas exige subir o áudio |
| Recorte de pessoa | **GPU local** (BiRefNet, como hoje) | Já funciona |
| Edição e harmonização da thumb | **GPU local**: Qwen-Image-Edit-2511 em **NVFP4** (Nunchaku) | A série 50 roda NVFP4 nativo. O arquivo rank 32 tem ~11 GB e é o candidato para 12 GB (caber sem tirar partes da placa: a medir). Pela API sairia ~US$ 0,15 por thumb com 4 variantes |
| Geração de fundo e objeto | **GPU local**: Z-Image-Turbo em FP8 (~6 GB) | Cabe com folga em 12 GB; 3 a 16 s por imagem 1024x1024 nos relatos de placas da classe (a medir) |
| Upscale, rosto, profundidade, objeto no quadro | **GPU local** (Real-ESRGAN, GFPGAN, Depth Anything V2 Small, Florence-2 + SAM 2) | Modelos pequenos, licenças livres (ver o estudo das thumbs) |
| Descrever quadros para o Claude | **GPU local** (Florence-2) | O Claude recebe texto em vez de imagem; só o juiz final vê imagens, reduzidas para ~1000 px |
| Render final | **NVENC** (HEVC ou AV1) por padrão, `libx264` como opção | Libera a CPU (dá para jogar renderizando). Gasta ~15 a 25% mais bits que o x265 lento para a mesma qualidade, irrelevante no upload em bitrate alto, já que as redes recodificam |
| Corte, roteiro, plano de corte | **Claude Sonnet 5.5** com cache | É julgamento; o Sonnet custa metade do Opus. Manter o Opus como opção nas Configurações |
| Juiz da thumb | **Claude Sonnet 5.5** com imagens reduzidas | O Opus fica como opção, se a qualidade pedir |
| Fichas do acervo, classificações | **Claude Haiku 5.5** | US$ 0,0004 por ficha: um LLM local não compensa a VRAM que tiraria do Whisper e das thumbs |
| Estudos e revisões de plano | **Claude Sonnet 5.5 pela Batch API** (rodam à noite) | Metade do preço; ninguém espera por eles. O suporte da busca na web dentro da Batch API está a confirmar na documentação |
| Precedentes e caminhos do Crescimento | **Claude Opus 5.5** com buscas limitadas | É onde a IA mais precisa pensar (regra do projeto). Cortar custo limitando buscas e o tamanho das páginas lidas (`max_content_tokens`), não trocando de modelo |
| Narração (algoritmos futuros) | **A decidir no teste (página Voz):** Qwen3-TTS local (Apache 2.0, lê português; medido: 4,5 GB, ~13 s por 10 s de fala) × ElevenLabs Flash v2.5 (US$ 0,05 por mil caracteres, preço oficial de 12/2026) | A voz é o que o público mais sente. Se a local não convencer, a API (~US$ 0,04 por minuto narrado) vira o caminho principal |
| Vídeo gerado por IA (futuro) | Fora deste estudo | O Wan 2.2 TI2V-5B cabe em 12 GB, mas leva minutos por clipe de 5 s; pede um estudo próprio, com os preços das APIs de vídeo |

### Quanto custa depois das mudanças (estimativa)

| Item | Hoje | Depois |
|---|---|---|
| Corte | US$ 0,112 (Opus) | ~US$ 0,05 (Sonnet; o cache ajuda pouco com uma chamada por vídeo) |
| Thumb (análise + escolha) | US$ 0,116 (Opus, imagens cheias) | ~US$ 0,03 (Sonnet, descrições locais e imagens reduzidas) |
| GPU local por vídeo | — | ~R$ 0,04 (Whisper + 4 thumbs + render, ~6 min de GPU, inferido) |
| **Por vídeo** | **~US$ 0,23** | **~US$ 0,08** |
| 90 vídeos por mês (3 contas, 1 por dia) | ~US$ 21 | ~US$ 7 |
| Estudos (4 por mês, ~US$ 2 cada) | ~US$ 8 | ~US$ 4 (Batch) |
| Crescimento (1 a 2 análises por mês) | ~US$ 2 a 4 | ~US$ 2 a 3 |
| **Mês** | **~US$ 31 a 33** | **~US$ 13 a 14** |

As contas de "depois" são inferidas a partir dos tokens reais acima e dos preços oficiais. A primeira semana na
máquina definitiva serve de conferência, pela tela de custos.

## Regras que saem deste estudo

- **Sem GPU, sem fallback:** o que roda com modelo local na GPU não ganha caminho alternativo (CPU ou API) só para
  funcionar em máquinas sem placa. Sem GPU, a feature fica desligada e a tela diz por quê.
- **A melhor ferramenta para cada tarefa:** modelo local na GPU, CPU ou API de terceiros. Uma API barata pode ser o
  caminho principal quando entrega mais que o modelo local (a narração é o primeiro candidato). O custo de cada chamada
  entra nos custos, como o do Claude.
- **Teto mensal:** um limite de gasto nas Configurações, somando Claude e APIs. Ao chegar a 80%, avisa; a 100%, pausa
  as chamadas pagas (os jobs esperam na fila) até o usuário subir o teto ou virar o mês.

## Requisito: a Central de modelos e parâmetros

Uma área das Configurações reúne o mosaico inteiro de modelos e parâmetros de todos os módulos, num lugar só:

- **Um grupo por módulo:** Claude (cada tarefa com modelo, esforço e buscas na web), transcrição, recorte, thumbs
  (modelos de edição e de geração, passos, precisão), render (codificador, preset, qualidade), voz, APIs de terceiros
  (ligada ou não, chave, preço de referência) e o teto mensal.
- **Tooltip em toda configuração:** o que ela é e a diferença prática entre as opções (por exemplo: "Sonnet: metade
  do preço do Opus, bom para cortes; Opus: mais cuidadoso, para planos"; "NVENC: rápido e libera a CPU; x264: arquivo
  um pouco menor, ocupa todos os núcleos").
- **Valor recomendado** marcado em cada campo, já preenchido como padrão. Os recomendados saem deste estudo e dos
  próximos, não de preferência fixa no código.
- **Auto mostra o que escolheu:** onde a opção é "Auto (pelo hardware)", a tela mostra a escolha feita e por quê
  ("large-v3 em float16: 12 GB de VRAM livre").
- O catálogo de `services/settings/catalog.py` já tem `hint`. Ganha um texto de ajuda por opção e o valor recomendado.
  Os grupos de hoje (chaves, WebDAV, conteúdo, acervo) continuam onde estão.
- Segue as regras de Interface: primeira vista enxuta (cada módulo recolhido em `<details>`) e respiro entre os campos.

## Roteiro em micro commits

Nada disto é implementado antes da máquina definitiva. Cada passo é descrito e aprovado antes, como de costume.

1. **Pendente 1** do `CLAUDE.md` (Gerações e Thumbs só com GPU), já descrito.
2. **Central de modelos e parâmetros:** a tela, os tooltips e os recomendados para o que já existe (Claude, Whisper,
   recorte). Os módulos novos entram nela conforme chegam.
3. **Cache de prompt** nas chamadas ao Claude, com o registro de `cache_read_input_tokens` em `llm_calls` e o custo
   calculado com os preços de cache.
4. **Batch API** para estudos e revisões de plano, depois de confirmar o suporte à busca na web.
5. **Modelos por tarefa:** Sonnet no corte e no juiz da thumb, Haiku nas fichas (só os padrões recomendados; tudo
   trocável na Central).
6. **Teto mensal** com aviso e pausa.
7. **NVENC no render**, com o `libx264` como opção.
8. **Job pesado seguro com a GPU ocupada:** conferir a VRAM livre antes de carregar o modelo (sem contar a do próprio
   modelo já carregado). Sem espaço, o job espera na fila e tenta de novo; um OOM da CUDA vira nova tentativa. O studio
   tem prioridade: nunca troca para um modelo pior nem força a carga (decisão do usuário, 03/12/2026: um jogo aberto
   por acaso não pode travar a máquina; as gerações devem rodar à noite).
9. **Thumbs, fase 1 e fase 2** (estudo das thumbs), com o NVFP4 na fase 2 e os 96 GB de RAM guardando os modelos para
   trocar rápido na GPU.
10. **Teste de voz:** Qwen3-TTS local × ElevenLabs Flash, decidido pelo ouvido, antes do primeiro algoritmo narrado.

## Fontes

- [Preços da API da Anthropic](https://platform.claude.com/docs/en/about-claude/pricing) (cache, Batch, busca e
  leitura na web)
- [Visão do Claude: resolução e custo em tokens](https://platform.claude.com/docs/en/build-with-claude/vision)
- [Qwen-Image-Edit-2511 em NVFP4 (Nunchaku)](https://huggingface.co/stuqiu/nunchaku-qwen-image-edit-2511) e
  [outro build NVFP4](https://huggingface.co/Bedovyy/Qwen-Image-Edit-2511-NVFP4/blob/main/README.md)
- [Nunchaku: hardware e precisão](https://deepwiki.com/mit-han-lab/nunchaku/1.2-hardware-compatibility-and-precision-selection)
- [Z-Image-Turbo: VRAM e velocidade](https://www.gpupartner.com/tools/vram-calculator/z-image-turbo) e
  [em 16 GB](https://runaihome.com/blog/z-image-turbo-16gb-vram-home-lab-image-gen-2026/)
- [NVENC × x264/x265 (2026)](https://www.forasoft.com/learn/video-quality/articles-vqm/encoder-comparison-x264-x265-svt-av1),
  [NVENC × CPU no mesmo nível de qualidade](https://ffmpeg-cookbook.com/en/articles/nvenc-vs-cpu-encoding/) e
  [NVENC AV1 na série 40/50](https://streamersize.com/blog/nvenc-av1-explained/)
- [Preços do fal (comparador)](https://pricepertoken.com/fal-ai-pricing) e
  [FLUX no fal](https://fal.ai/learn/tools/flux-image-generation-api)
- [Preços de transcrição (2026)](https://tryspeakly.com/blog/transcription-providers-comparison) e
  [Whisper por provedor](https://modelslab.com/whisper-api)
- [Preços de TTS (2026)](https://www.assemblyai.com/blog/tts-api-pricing)
- [TTS abertos com licença comercial](https://www.aivoicebase.com/blog/best-open-source-text-to-speech-models) e
  [TTS locais comparados](https://vdf.ai/blog/best-local-tts-models/)
- [Wan 2.2 por VRAM](https://localaimaster.com/blog/wan-vram-requirements-by-gpu) e
  [vídeo local em 2026](https://insiderllm.com/guides/local-ai-video-generation/)
- [Tarifas de energia 2026 (Aneel, via Movimento Econômico)](https://movimentoeconomico.com.br/economia/energia/2026/06/12/tarifa-de-energia-sobe-86-em-2026-com-alivio-de-ate-58-no-norte-e-nordeste/)
