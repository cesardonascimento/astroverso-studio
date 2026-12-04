# Estudo: thumbs dos grandes canais e o plano de thumbs automáticas

Feito em 03/12/2026. Objetivo: entender o que as thumbs de canais grandes e consolidados têm em comum e desenhar como o
studio pode gerar thumbs com a mesma qualidade, sozinho, com IA local (de preferência na GPU) e o acervo.

## Método

- 10 canais grandes de nichos bem diferentes.
- Dos 30 vídeos mais recentes de cada um (aba Vídeos, sem Shorts), os 3 com mais visualizações, lidos com o yt-dlp
  (`--flat-playlist`) e as thumbs baixadas em `maxresdefault`.
- As imagens não ficam no repositório (são dos canais). Os links abaixo abrem a thumb e o vídeo. As visualizações e os
  títulos são do dia do estudo.

## Amostra

| Canal (nicho) | Vídeo | Views | Thumb |
|---|---|---|---|
| MrBeast (desafios) | [Eat Everything In A Grocery Store, Win $1,000,000](https://www.youtube.com/watch?v=plN7JMbadRg) | 371 mi | [ver](https://i.ytimg.com/vi/plN7JMbadRg/maxresdefault.jpg) |
| | [I Saved 1,000 Animals From Dying](https://www.youtube.com/watch?v=Oo9EbArcQ1c) | 258 mi | [ver](https://i.ytimg.com/vi/Oo9EbArcQ1c/maxresdefault.jpg) |
| | [Survive 30 Days Trapped In The Sky, Win $250,000](https://www.youtube.com/watch?v=ZFoNBxpXen4) | 247 mi | [ver](https://i.ytimg.com/vi/ZFoNBxpXen4/maxresdefault.jpg) |
| Mark Rober (ciência e engenharia) | [Mark Rober vs Dude Perfect - Ultimate Robot Battle](https://www.youtube.com/watch?v=P4gNS0Iiu0Q) | 139 mi | [ver](https://i.ytimg.com/vi/P4gNS0Iiu0Q/maxresdefault.jpg) |
| | [Octopus vs Underwater Maze](https://www.youtube.com/watch?v=7__r4FVj-EI) | 119 mi | [ver](https://i.ytimg.com/vi/7__r4FVj-EI/maxresdefault.jpg) |
| | [Acid vs Lava - Testing Liquids That Melt Everything](https://www.youtube.com/watch?v=JdFRjsEZrmU) | 102 mi | [ver](https://i.ytimg.com/vi/JdFRjsEZrmU/maxresdefault.jpg) |
| Dude Perfect (esporte) | [How Many Balloons To Fly?](https://www.youtube.com/watch?v=A10M15TdZpI) | 47 mi | [ver](https://i.ytimg.com/vi/A10M15TdZpI/maxresdefault.jpg) |
| | [Dude Perfect vs Robots](https://www.youtube.com/watch?v=rWt4ME_xyfM) | 34 mi | [ver](https://i.ytimg.com/vi/rWt4ME_xyfM/maxresdefault.jpg) |
| | [Highest Dunk Wins](https://www.youtube.com/watch?v=dgr4_G8-7F8) | 20 mi | [ver](https://i.ytimg.com/vi/dgr4_G8-7F8/maxresdefault.jpg) |
| MKBHD (tecnologia) | [iPhone 18 Pro/Duo Impressions](https://www.youtube.com/watch?v=Od6M0AXpcxQ) | 28 mi | [ver](https://i.ytimg.com/vi/Od6M0AXpcxQ/maxresdefault.jpg) |
| | [Xiaomi 18 Pro Max](https://www.youtube.com/watch?v=DkUuOr21v4s) | 15 mi | [ver](https://i.ytimg.com/vi/DkUuOr21v4s/maxresdefault.jpg) |
| | [iPhone Duo Review](https://www.youtube.com/watch?v=ESABTN4VtrA) | 13 mi | [ver](https://i.ytimg.com/vi/ESABTN4VtrA/maxresdefault.jpg) |
| Kurzgesagt (ciência animada) | [AI Just Crossed the Terrifying Line](https://www.youtube.com/watch?v=ujkD4SxPKOI) | 24 mi | [ver](https://i.ytimg.com/vi/ujkD4SxPKOI/maxresdefault.jpg) |
| | [This Woman Cured Her Cancer with an Insane Method](https://www.youtube.com/watch?v=0NY2gAftzJE) | 21 mi | [ver](https://i.ytimg.com/vi/0NY2gAftzJE/maxresdefault.jpg) |
| | [We Finally Know More About Humanity's First Civilization](https://www.youtube.com/watch?v=_y9JuojAIg0) | 13 mi | [ver](https://i.ytimg.com/vi/_y9JuojAIg0/maxresdefault.jpg) |
| Joshua Weissman (comida) | [I Tried Fast Food That No Longer Exists](https://www.youtube.com/watch?v=Fye5U5VtgzM) | 9 mi | [ver](https://i.ytimg.com/vi/Fye5U5VtgzM/maxresdefault.jpg) |
| | [I Tried Every Viral Street Food in Japan](https://www.youtube.com/watch?v=AJiGaXRsFNU) | 7,1 mi | [ver](https://i.ytimg.com/vi/AJiGaXRsFNU/maxresdefault.jpg) |
| | [I Tried Every Viral Restaurant in America](https://www.youtube.com/watch?v=yVMQ-jlwTZI) | 6,7 mi | [ver](https://i.ytimg.com/vi/yVMQ-jlwTZI/maxresdefault.jpg) |
| Graham Stephan (finanças) | [The Housing Market Is Completely F*d](https://www.youtube.com/watch?v=BWNOdHB8TKA) | 2 mi | [ver](https://i.ytimg.com/vi/BWNOdHB8TKA/maxresdefault.jpg) |
| | [The Fed Just Froze Rates](https://www.youtube.com/watch?v=MN82nDZ8eXo) | 791 mil | [ver](https://i.ytimg.com/vi/MN82nDZ8eXo/maxresdefault.jpg) |
| | [Americans Are Running Out Of Money](https://www.youtube.com/watch?v=QME9W1RdkGU) | 703 mil | [ver](https://i.ytimg.com/vi/QME9W1RdkGU/maxresdefault.jpg) |
| Johnny Harris (geopolítica) | [The Modern Middle East, Explained](https://www.youtube.com/watch?v=bLOEhycMG78) | 8,1 mi | [ver](https://i.ytimg.com/vi/bLOEhycMG78/maxresdefault.jpg) |
| | [Is Fascism Back?](https://www.youtube.com/watch?v=GV8KGcFqeLc) | 7,9 mi | [ver](https://i.ytimg.com/vi/GV8KGcFqeLc/maxresdefault.jpg) |
| | [The REAL reason the US can't beat Iran](https://www.youtube.com/watch?v=-DDbYSg0Alw) | 6,7 mi | [ver](https://i.ytimg.com/vi/-DDbYSg0Alw/maxresdefault.jpg) |
| Markiplier (games) | [I Can Smell You From Here](https://www.youtube.com/watch?v=D9imslSDsOg) | 5,1 mi | [ver](https://i.ytimg.com/vi/D9imslSDsOg/maxresdefault.jpg) |
| | [ROAM0120.exe](https://www.youtube.com/watch?v=rMvqiIWGZ5g) | 4,7 mi | [ver](https://i.ytimg.com/vi/rMvqiIWGZ5g/maxresdefault.jpg) |
| | [3 Idiots Try To Cheat Death](https://www.youtube.com/watch?v=zGhJeLMIhbk) | 4,3 mi | [ver](https://i.ytimg.com/vi/zGhJeLMIhbk/maxresdefault.jpg) |
| Manual do Mundo (ciência, BR) | [Tudo o que tem numa nota de real](https://www.youtube.com/watch?v=xvJsVsiQzb0) | 3,5 mi | [ver](https://i.ytimg.com/vi/xvJsVsiQzb0/maxresdefault.jpg) |
| | [Percarbonato de sódio tira manchas?](https://www.youtube.com/watch?v=QQodK3SMsFA) | 3,1 mi | [ver](https://i.ytimg.com/vi/QQodK3SMsFA/maxresdefault.jpg) |
| | [Churrasqueira esquenta piscina?](https://www.youtube.com/watch?v=U57EdncoDM4) | 3 mi | [ver](https://i.ytimg.com/vi/U57EdncoDM4/maxresdefault.jpg) |

## O que cada canal faz

- **MrBeast:** cena encenada e impossível (comendo o mercado inteiro, leão ferido com gesso, plataforma no céu com
  helicóptero). Rosto com olhar fixo na câmera, expressão contida. Texto só como contador ("DAY 201",
  "ANIMAL #967"), no canto. O leão e o céu são claramente montagem com IA ou 3D.
- **Mark Rober:** o objeto herói enorme e o conflito (robô contra robô com fogo, polvo saindo do labirinto, ácido e lava
  dentro de capôs de carro). Nenhum texto. Fundo limpo (o labirinto branco) ou simétrico, com a pessoa no centro.
- **Dude Perfect:** ação congelada e perspectiva exagerada (a mão sai da tela, o cartaz "321?"). Um robô gerado ao
  lado de uma pessoa real. Um plano aberto e dramático, com luz de palco.
- **MKBHD:** o produto ocupa a tela, fundo azul liso, rosto atrás do produto e cortado pelo enquadramento. Uma seta
  vermelha grossa quando compara. Brilho na borda do aparelho.
- **Kurzgesagt:** ilustração, não foto. 2 ou 3 palavras enormes e brancas no topo ("WE LOST CONTROL", "100% VIRUS",
  "LOST FOREVER"), brilho neon, cores saturadas, uma seta desenhada.
- **Joshua Weissman:** a mesma expressão cética em toda thumb (marca), a comida grande e nítida em primeiro plano, um
  rótulo curto em minúsculas ("extinct.") com seta fina, selo de prova social ("70M views" com o logo do TikTok).
- **Graham Stephan:** faixa falsa de telejornal ("NEWS ALERT", "8% MORTGAGE RATES") que ocupa um terço de baixo,
  mão no queixo, uma figura pública recortada ao lado, placa de "FORECLOSURE".
- **Johnny Harris:** mapa escuro com o país em vermelho, bandeiras em ícones octogonais, rosto sério à direita olhando
  para a câmera, tarja preta nos olhos de uma figura histórica. Texto curto com efeito de pincel.
- **Markiplier:** arte do próprio jogo (pintura, ruído de TV), terror, letra à mão. Cabeças recortadas e coladas
  em corpos de esqueleto: humor de colagem.
- **Manual do Mundo:** apresentador apontando ou surpreso à esquerda, seta grossa até o objeto, rótulo em fita
  ("Percarbonato de sódio"), logo do canal sempre no canto de cima à esquerda, cores vivas.

## Padrões, do mais forte para o mais fraco

1. **Uma cena, não um quadro do vídeo.** Quase nenhuma é um frame cru: são montagens retocadas, várias feitas ou
   completadas com IA. O vídeo dá a pessoa e o assunto; a thumb monta o cenário ideal.
2. **2 ou 3 elementos, no máximo:** pessoa, objeto do assunto e contexto. Um ponto focal só, com espaço vazio em volta.
3. **Luz unificada.** A pessoa recortada recebe a luz e a cor da cena (contorno de luz, brilho, sombra coerente). É o
   que separa o profissional da colagem.
4. **Pouco texto ou nenhum.** Cerca de metade das 30 não tem texto. Quando tem: 1 a 3 palavras, um contador ou um selo.
5. **Gráficos diretos:** seta, círculo, selo, bandeira, faixa de telejornal, mapa, rótulo em fita.
6. **Expressão contida e olhar na câmera.** Ceticismo, preocupação e espanto discreto; o grito é raro.
7. **Identidade fixa:** a mesma pessoa, uma expressão de marca, o logo no mesmo canto, a mesma paleta.
8. **Foto da pessoa de alta qualidade:** nítida e bem iluminada, com cara de ensaio, não de quadro comprimido.

## O studio hoje

O algoritmo `quadros`: o Claude escolhe o momento → quadros mais nítidos → BiRefNet recorta a pessoa → fundo (quadro
desfocado ou imagem do acervo) → texto. Cobre o padrão 6 e parte do 7. Faltam:

- **Cena:** o fundo é o próprio vídeo desfocado; falta o objeto herói, os acessórios e o contexto.
- **Harmonização:** a pessoa fica colada, sem a luz da cena.
- **Qualidade da pessoa:** o quadro de vídeo tem pouca resolução e compressão.
- **Gráficos:** setas, selos, contadores, faixas, bandeiras e mapas.
- **Variantes sem texto:** todos os modelos de estilo partem do texto.
- **Revisão visual:** ninguém olha a thumb pronta no tamanho em que ela aparece no celular.

## Arquitetura proposta: o Claude como diretor de arte, material primeiro e IA por último

```
vídeo + título ─► 1. Briefing de cena (Claude) ─► 2. Resolver materiais ─► 3. Pessoa
                                                   acervo → bancos → IA     melhor quadro ou banco de rostos
                                                                            + upscale e rosto
      6. Juiz (Claude vê em 168 px) ◄── 5. Harmonizar (IA) ◄── 4. Montar camadas (lib/thumbnail)
             │ nota baixa → corrige 1 vez                        texto e gráficos sempre por cima
             ▼
         3 variantes
```

1. **Briefing de cena.** O `analyze.md` devolve, para cada variante, um **conceito** do catálogo (reação + objeto,
   confronto, objeto herói, antes e depois, explicador com mapa ou ícones, cena encenada), os **elementos** (pessoa e
   expressão, objeto herói, acessórios, fundo, gráficos), cada um com uma busca curta, e o **texto**, que é opcional.
2. **Resolver materiais**, em degraus:
   - **Acervo:** `SearchAcervo` nas fichas.
   - **Bancos de mídia ligados:** Pexels, Pixabay e os que entrarem (Wikimedia Commons para bandeiras, mapas e
     figuras públicas com licença; Openverse). O que vier é importado para o acervo, como já acontece.
   - **Geração por IA (só com GPU):** grava no acervo em `gerado/<busca>/`, com o prompt e o selo "gerado por IA" na
     ficha. A próxima thumb que pedir a mesma coisa já acha.
   - Todo recorte (objeto ou pessoa) fica no acervo como PNG transparente ao lado do original, para não recortar de
     novo.
3. **Pessoa.** Candidatos: os quadros do vídeo (como hoje) e um **banco de rostos do canal**, com fotos posadas do
   criador no acervo e a expressão na ficha (é o que os grandes fazem). Depois, upscale e restauração leve do rosto.
4. **Montagem.** O `lib/thumbnail` ganha um kit de gráficos (seta, círculo, selo, contador, faixa de telejornal,
   bandeira, rótulo em fita) e um acabamento determinístico (gradação de cor, contorno de luz, brilho, sombra,
   vinheta, nitidez). Texto e gráficos são sempre desenhados pelo PIL, nítidos e exatos, nunca pela IA de imagem.
5. **Harmonizar (só com GPU).** Uma edição por IA com força baixa unifica luz, cor e sombras da montagem, com
   máscara protegendo o rosto (a identidade não muda). O texto entra depois.
6. **Juiz.** O Claude vê as 3 variantes no tamanho do celular (168x94) e grande, dá nota para legibilidade, ponto
   focal, contraste, emoção, curiosidade e se a thumb promete só o que o vídeo entrega, e pede uma rodada de
   correção. Antes dele, checagens sem custo: contraste do texto, tamanho do rosto, área de texto e saliência
   (OpenCV).

## GPU: sem placa dedicada, a feature fica desligada

Decisão do usuário (03/12/2026): o que depende de GPU **só existe com GPU**. Sem placa dedicada, a feature (ou o
pedaço dela) fica desligada e a tela diz por quê. Nada de caminho alternativo por CPU ou por serviço externo, a não
ser quando a CPU já dá um resultado bom (como o recorte com BiRefNet, que já roda na CPU).

| Pedaço | Sem GPU |
|---|---|
| Briefing de cena, materiais do acervo e dos bancos, gráficos, acabamento, juiz | funciona |
| Recorte de pessoa e de objeto (BiRefNet, SAM 2, Florence-2) | funciona (mais devagar) |
| Harmonização, geração de fundo e objeto, upscale e restauração de rosto | desligado |

"GPU compatível" é uma NVIDIA que roda os modelos abaixo. Nenhuma placa específica é exigida: como no Whisper e no
recorte, o studio escolhe o modelo e a precisão pela VRAM e pela compute capability detectadas.

## Ferramentas (GPU NVIDIA)

Os números de VRAM são dos modelos; a escolha entre as versões quantizadas fica com o studio, pelo hardware.

| Papel | Modelo ou ferramenta | Licença | Observação |
|---|---|---|---|
| Edição e harmonização | **Qwen-Image-Edit-2511** | Apache 2.0 | Em 12 GB, só quantizado (Nunchaku 4 bits). A melhor edição aberta com licença livre hoje |
| Edição, alternativa | FLUX.1 Kontext [dev] | não comercial (BFL) | FP8 roda em 12 GB. Ver a seção de licenças |
| Gerar fundo e objeto | **Z-Image-Turbo** (6B, 8 passos) | Apache 2.0 | Rápido; o cartão pede 16 GB, em FP8 deve caber (a confirmar) |
| Geração, alternativa | FLUX.2 [klein] 4B / 9B | 4B Apache 2.0; 9B não comercial | O FLUX.2 [dev] (32B) não cabe em 12 GB |
| Aceleração | **Nunchaku** (SVDQuant, NVFP4) | Apache 2.0 | NVFP4 nas placas Blackwell (série 50), INT4 nas anteriores; o projeto relata cerca de 3x sobre BF16 |
| Recorte | BiRefNet (já usado) + SAM 2 | MIT / Apache 2.0 | SAM 2 recorta objeto a partir de um ponto ou caixa |
| Achar o objeto no quadro | Florence-2 ou Grounding DINO | MIT / Apache 2.0 | "o celular" vira uma caixa no quadro |
| Upscale | Real-ESRGAN | BSD | Quadro de vídeo para 4K |
| Rosto | GFPGAN (ou CodeFormer) | Apache 2.0 (CodeFormer: S-Lab, não comercial) | Restauração leve |
| Profundidade | Depth Anything V2 (Small ou Large) | Small Apache 2.0; Large CC BY-NC | Desfoque de fundo e sombras |
| Reiluminação | IC-Light v1 | Apache 2.0 (a confirmar) | Opcional: o Qwen-Edit já reilumina por instrução |

### Licenças não comerciais num studio de uso próprio

O studio é de uso próprio, mas os vídeos são monetizados. As licenças não comerciais da BFL (FLUX) dizem duas coisas
que puxam para lados opostos:

- **A saída é livre:** a imagem gerada pode ser usada "para qualquer fim, inclusive comercial", exceto treinar modelos
  concorrentes (cláusula de Output; o cartão do FLUX.2 [dev] no Hugging Face repete isso).
- **O uso do modelo é restrito:** o "fim não comercial" vale "só enquanto o licenciado não recebe pagamento direto ou
  indireto decorrente do uso". Gerar thumbs para um canal que ganha dinheiro pode ser lido como pagamento indireto.

Na prática, um uso pessoal assim dificilmente chama atenção, mas a letra da licença é ambígua. Não é parecer jurídico.
Como o melhor modelo de edição (Qwen-Image-Edit) e os de geração rápida (Z-Image-Turbo, FLUX.2 klein 4B) são Apache
2.0, a proposta era usar os livres por padrão. **Decisão do usuário (03/12/2026):** só modelos de licença livre;
os não comerciais (FLUX e afins) ficam de fora.

## Infraestrutura

Um **4º serviço no compose**, `imagegen`: torch (cu128), diffusers e nunchaku, com uma API interna pequena, e o
cliente em `lib/imagegen`.

- A imagem do app continua leve (sem torch).
- Carrega um modelo por vez e descarrega quando fica parado.
- Os jobs de GPU passam por uma fila só, para não disputar VRAM com o Whisper large-v3.
- Sobe só com o `compose.gpu.yaml`; sem ele, as features da GPU ficam desligadas.

Muda a "Arquitetura decidida" do `CLAUDE.md` (hoje são três peças): precisa da aprovação do usuário. Alternativa:
ComfyUI sem tela com fluxos salvos (mais flexível, mas é outra ferramenta grande para manter, e é GPL).

## Regras de segurança da thumb

- **Nunca gerar uma pessoa real além do criador.** Figura pública vem do acervo ou do Commons, com licença.
- **Logos de marca** só quando o vídeo é sobre a marca.
- **A thumb promete só o que o vídeo mostra** (regra de práticas enganosas do YouTube); o juiz confere.
- **Rótulo de IA:** o YouTube exige divulgar conteúdo realista gerado ou alterado por IA. Guias de terceiros dizem que
  a thumb não precisa, mas o texto oficial não confirma. A ficha de cada material gerado guarda o selo "gerado por
  IA".

## Roteiro em micro commits

**Fase 1 (CPU já basta):**

1. Kit de gráficos e 4 modelos de estilo novos tirados deste estudo (objeto herói, confronto, explicador com mapa,
   cena encenada), com variantes sem texto.
2. Briefing de cena no `analyze.md` e o resolvedor de materiais (acervo, depois bancos), com os recortes guardados
   no acervo.
3. Recorte de objetos (Florence-2 + SAM 2).
4. Acabamento determinístico (gradação de cor, contorno de luz, brilho, sombra) e as checagens de legibilidade.
5. O juiz Claude com uma rodada de correção.

**Fase 2 (GPU):**

6. Serviço `imagegen` com Qwen-Image-Edit-2511 (quantizado pela placa: NVFP4 ou INT4) para harmonizar, mais Real-ESRGAN e GFPGAN.
7. Geração do material que faltar (Z-Image-Turbo), gravado no acervo.
8. Banco de rostos do canal: fotos posadas, com a expressão de cada uma.

**Fase 3:** aprendizado com o teste A/B do YouTube ("Testar e comparar"), que vira notas no estilo do canal.

## Fontes

- [Guia de modelos de edição em GPU (Spheron, 2026)](https://www.spheron.network/blog/deploy-open-source-ai-image-editing-models-gpu-cloud-2026/)
- [Kontext × Qwen × Step1X](https://builderai.tools/blog/ai-image-editing-flux-kontext-qwen-image-edit-step1x)
- [FLUX.2 no Hugging Face](https://huggingface.co/blog/flux-2) e [cartão do FLUX.2 [dev]](https://huggingface.co/black-forest-labs/FLUX.2-dev)
- [FLUX.2 [klein] (BFL)](https://bfl.ai/blog/flux2-klein-towards-interactive-visual-intelligence) e [licença do klein local](https://help.bfl.ai/articles/7108141705-can-i-run-or-fine-tune-flux-2-klein-locally)
- [Licença do FLUX.2 [dev] resumida](https://openweightlicenses.com/model/flux-2-dev/black-forest-labs-flux-2-dev)
- [NVIDIA sobre FLUX.2](https://blogs.nvidia.com/blog/rtx-ai-garage-flux-2-comfyui)
- [SVDQuant NVFP4 (MIT Han Lab)](https://hanlab.mit.edu/blog/svdquant-nvfp4), [Nunchaku no diffusers](https://huggingface.co/blog/nunchaku-diffusers), [Nunchaku Qwen-Image-Edit](https://huggingface.co/nunchaku-ai/nunchaku-qwen-image-edit)
- [Z-Image-Turbo](https://huggingface.co/mrfakename/Z-Image-Turbo/blob/main/README.md) e [em 16 GB](https://runaihome.com/blog/z-image-turbo-16gb-vram-home-lab-image-gen-2026/)
- [YouTube: divulgação de conteúdo alterado ou sintético](https://support.google.com/youtube/answer/14328491) e [rótulos de IA, maio de 2026](https://blog.youtube/news-and-events/improving-ai-labels-viewers-creators/)
