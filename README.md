# Astroverso Studio

## O que é

Estúdio de vídeos com IA, num app web próprio. Você escolhe um algoritmo de geração, as redes de destino e a
estratégia de cada uma; a IA produz o roteiro, você aprova ou edita, e recebe o vídeo pronto.

- **Guarda-chuva:** num repositório, o app (`studio`), o banco (Postgres), o armazenamento de vídeos (S3), o backup e
  as ferramentas (transcrição, recorte...), cada uma no seu container. Sobem juntas, numa máquina só.
- **Features que dependem de ferramentas:** Gerações precisam do download, da transcrição e do vídeo (FFmpeg), e
  Thumbs, da transcrição, do recorte e do vídeo (uma thumb de vídeo do YouTube também usa o download).
  Na subida, o app confere as ferramentas; se falta alguma (sem GPU, a transcrição não existe), a página da feature
  diz o que falta, por quê e como ligar, e nada é criado. O resto do studio funciona sempre.
- **Algoritmos, redes e estratégias:** cada pedido usa um algoritmo de geração e uma ou mais redes de destino (TikTok,
  YouTube, Instagram, Facebook e Kwai). Cada rede tem formato, duração e estratégias próprias (viral, emotivo, motivador, informativo...), escritas em `.md`. Na
  estratégia **Auto**, a IA escolhe a que mais combina com o vídeo. Cada versão do roteiro guarda o texto da
  estratégia usada.
- **Fila:** cada etapa é um job com até 3 tentativas (espera de 1, 4 e 16 minutos entre elas). Uma falha
  definitiva fica registrada no histórico da geração.
- **Backup diário do banco:** um dump por dia em `BACKUP_DIR`, guardando os 30 mais novos. Não depende de horário:
  ao subir e a cada 15 minutos, confere se o mais novo tem mais de 24 h; com o servidor desligado por dias, o backup
  sai nos primeiros minutos depois de ligar. Cada dump é gravado como `.partial` e só ganha o nome final no fim.
- **Vídeos como arquivos comuns:** o S3 (versitygw) grava cada objeto como arquivo numa pasta do disco, fácil de
  navegar e de copiar para backup.

- **Dashboard:** a página inicial e o primeiro item do menu. Por enquanto vazia; vai reunir os indicadores do studio.
- **Nova geração em três passos:** escolha o algoritmo, preencha o pedido (os campos e os parâmetros vêm do
  algoritmo) e marque as redes, com estratégia, enquadramento, legenda e a opção de renderizar sem esperar a aprovação.
- **Parâmetros do algoritmo:** ajustes de montagem que valem para a geração inteira e não chamam a IA. Mudam na
  criação, no cartão da página da geração, na aprovação do roteiro e no **Renderizar de novo**, e valem para os
  próximos renders. O histórico registra cada mudança e o resultado mostra os valores usados em cada versão.
- **Acompanhar e aprovar:** a página da geração mostra as etapas ao vivo (atualiza sozinha enquanto há algo em
  andamento) e o histórico. O roteiro de cada rede pode ser editado antes de aprovar: título, texto da tela, legenda,
  hashtags e o início e o fim de cada trecho (ajustados às palavras). Também dá para pedir outro roteiro com
  instruções, cancelar e tentar de novo uma etapa que falhou.
- **Resultado:** player (lê do S3 pelo app, com avanço no vídeo), download com o nome `yyyyMMddHHmm - título.mp4`,
  versões anteriores, pedido de alteração (muda só o que foi pedido e renderiza direto) e render de novo com outro
  enquadramento ou legenda, sem chamar a IA.
- **Apagar o original:** libera o espaço do vídeo baixado do YouTube. Os cortes prontos ficam; novos roteiros e renders
  daquela geração deixam de ser possíveis.
- **Listagem:** todas as gerações, com filtros por situação e o custo da IA.
- **Contas:** cada página ou canal que você tem nas redes, com várias contas na mesma rede. Cada conta tem os
  mercados-alvo (países) e um histórico de medições (seguidores e views em 30 dias), digitadas à mão por enquanto.
  Uma conta arquivada sai da lista, mas o histórico fica. Ao cadastrar, um tutorial curto da rede escolhida mostra
  como preparar a conta (tipo de conta, país, programa de ganho e requisitos), com fontes e data, em
  `content/networks/<rede>/setup.md`.
- **Estudos de mercado:** o Claude pesquisa na web (busca da própria API) e dá a cada item um termômetro de 0 a 100,
  que vira um nível: baixo, médio, alto ou bombando. Cada visão é atualizada à parte, com o botão **Atualizar
  estudo**, e roda na fila. Antes de rodar, você marca o que atualizar e ajusta a pesquisa (modelo, máximo de buscas
  e esforço; o padrão é o mais barato). Cada atualização é um estudo novo: o mais recente aparece no topo e os
  anteriores ficam no histórico. O que não foi marcado é copiado do estudo anterior, para o mais recente mostrar sempre
  tudo, e cada rede e país mostra a data em que foi atualizado (com link para o estudo em que foi medido). Cada estudo
  guarda as notas, a justificativa, as fontes (com selo de oficial), as páginas vistas, o prompt e os parâmetros
  usados, as buscas e o custo. Um item sem fontes nesta pesquisa (as buscas acabaram antes) ganha a tag **não
  verificado**.
  - **Redes:** a tendência de monetização de cada rede para vídeos curtos, com os programas de ganho, os requisitos,
    quanto pagam e se valem para o país onde o criador mora (nas Configurações).
  - **Países:** o potencial de cada país para monetizar vídeos curtos. O valor exato por mil views é raro e entra
    como bônus; a nota vem de quatro sub-notas, cada uma com a evidência e o selo **medido** (dado com fonte) ou
    **inferido** (sinal indireto): valor do público (o mercado de anúncios paga bem ou mal), tamanho do público,
    crescimento e acessibilidade para quem mora no país do criador. A nota final é a média ponderada, com os pesos em
    `countries.md`. O estudo tem duas etapas: uma pesquisa só compara o valor de todos os países marcados (tabelas de
    CPM e RPM costumam trazer vários países juntos), e cada país tem a própria pesquisa de perfil (usuários e
    crescimento de cada rede, tendências), com a leitura das páginas inteiras dos relatórios. Você escolhe os países
    (o Brasil vem marcado); um país que falhar é copiado do estudo anterior sem estragar os outros.
    **Postar do país do criador:** o perfil de cada país também diz, rede por rede, se uma conta registrada no país
    onde o criador mora (nas Configurações) alcança o público dele (sim, parcial ou não), se ganha com essas views e
    como fazer isso de forma legítima, com a fonte (selo oficial quando é da rede) ou o selo **inferido**. O próprio
    país do criador é sempre sim. Estudos antigos mostram **não pesquisado** até serem refeitos.
  - **Assuntos:** o que está em alta agora num país e em cada rede. Você escolhe o país (o formulário vem vazio, com
    sugestões rápidas: os países que já têm estudo de Países e ainda não têm de Assuntos, do maior potencial para o
    menor; um clique escolhe e troca o país) e as redes. Antes de chamar o Claude, o studio lê as buscas em alta no
    Google do país (Google Trends, com o volume), as manchetes (Google Notícias), os artigos mais lidos da Wikipedia
    no país e, com a chave da API do YouTube, os vídeos mais populares do YouTube no país (com visualizações, curtidas e
    comentários). Esses dados viram a base da pesquisa e ficam guardados no estudo; os do YouTube vão para a etapa da
    rede YouTube. Uma pesquisa acha os assuntos em alta no país a partir desses dados (e da busca na web), uma por
    rede acha os da rede (hashtags, sons, vídeos em alta) e reconhece os mesmos assuntos, e uma última dá o valor das
    categorias encontradas. Cada assunto tem dois termômetros (em alta, no país e em cada rede; e a monetização da
    categoria), a evidência com o selo medido ou inferido, por que está em alta e uma ideia de corte. A tela tem uma
    aba por país estudado e, dentro dela, um seletor de onde o assunto está em alta: "Buscas e notícias" (Google
    Trends, Google Notícias e Wikipedia) ou cada rede. Assuntos não são copiados entre estudos; o atual é o mais
    recente de cada país.
- **Categorias:** um assunto é do momento ("lançamento do GTA 6"); a categoria é o tema duradouro ("jogos"). A base de
  categorias cresce sozinha com os estudos de Assuntos: o Claude recebe as que já existem e só cria uma nova quando
  nenhuma serve. Cada assunto fica ligado à sua categoria. As categorias se agrupam em categorias-mãe (Esportes,
  Música...), só para organizar: os estudos, as notas e o nicho de cada conta são sempre da subcategoria (Futebol
  americano, K-pop), porque o valor e o público mudam muito dentro de um mesmo grupo. O Claude devolve a subcategoria
  de cada assunto com a categoria dela; uma subcategoria que já tem categoria nunca muda de grupo, e uma
  subcategoria nunca vira categoria. A aba **Categorias** dos estudos lista a base agrupada por
  categoria (cada grupo recolhido, com a melhor nota), com quantos assuntos e estudos cada subcategoria teve e o valor mais recente, e as melhores combinações de país e rede para cada
  uma, calculadas com os estudos atuais, sem pesquisa nova: a média ponderada do valor da categoria, do potencial do
  país, da monetização da rede e do quanto a categoria está em alta ali (pesos e quantas combinações mostrar em
  `content/studies/categories.md`). Dinheiro primeiro: a nota nunca passa da média do valor e da monetização da rede
  mais uma margem (`money_margin`), e a combinação segurada por esse teto mostra o aviso "Limitada pelo dinheiro". Valor e em alta vêm do mais recente entre o estudo de Assuntos do país e o
  estudo de nicho da subcategoria no país; o potencial do país, o postar daqui e a monetização da rede vêm dos estudos
  de Países e de Redes e, sem eles, do estudo de nicho. Uma parte sem estudo fica de fora da conta e aparece como
  aviso. Uma combinação em
  que o criador não alcança ou não ganha com o público postando do país dele (estudo de Países) sai do ranking e
  aparece embaixo; com alcance ou ganho parcial, ou sem essa pesquisa, ganha um aviso.
- **Estudo de nicho:** pelo botão **Estudar nicho** da aba Categorias (ou pelo **Estudar** de cada subcategoria, que
  já preenche o nicho), estuda um nicho digitado em texto livre ("pesca esportiva", "NFL") nas redes marcadas, nos
  países escolhidos (até 5) ou nos que o Claude achar mais promissores (**Achar os melhores**: uma pesquisa escolhe
  até 5 países onde o nicho tem público e anunciantes e onde o criador alcança e ganha postando do país dele, com o
  porquê de cada um). O Claude primeiro identifica a subcategoria (reaproveita a parecida da base ou cria uma
  nova, dentro de uma categoria) e o termo de busca no idioma de cada país; um texto largo demais ("esportes") é
  recusado com as subcategorias que daria para estudar. Depois, para cada país, o studio lê a busca do termo no
  Google Notícias (30 dias) e, com a chave da API do YouTube, os vídeos mais vistos da busca no YouTube do país (90
  dias), e o Claude dá o valor do nicho no país, o potencial do país, se dá para postar daqui em cada rede, o quanto
  o nicho está em alta e quanto paga cada rede para esse público, e os assuntos do momento dentro dele. Assim o
  estudo funciona sozinho, sem estudos de Redes, Países ou Assuntos (prompts em `content/studies/niche.md`,
  `niche_identify.md` e `niche_countries.md`). A aba Categorias mostra o estudo em andamento e o histórico dos
  estudos de nicho, recolhido.
- **Crescimento:** análises que levam as contas até a monetização. Antes de rodar, você marca os objetivos (renda mais
  rápida, crescimento mais rápido, renda a longo prazo, menos trabalho; um `.md` cada em `content/growth/goals/`), diz
  quantos vídeos por semana consegue publicar, escreve suas restrições e preferências ("não faço lives"; vem
  preenchido com o da última análise e entra em todas as etapas, das buscas aos planos das contas) e ajusta a pesquisa
  (o padrão é o modelo mais caprichado, com esforço alto). A tela avisa quando falta um estudo ou ele está velho
  (prazos em `content/growth/analysis.md`). O studio junta, sem IA, os estudos atuais (Redes com programas e
  requisitos, Países, Assuntos e as melhores combinações das Categorias, cada nicho com a categoria dele), as contas com a última medição e as
  estratégias do catálogo, e guarda essa cópia na análise, em **Dados usados**. Cada análise é independente e roda na
  fila; a tela de Crescimento lista todas numa tabela (situação, objetivos, caminho escolhido, data e custo), e
  **Visualizar** abre os detalhes de uma.
  - **Precedentes:** o Claude pesquisa na web casos reais de contas que cresceram ou monetizaram nas melhores
    combinações de nicho, país e rede (sem combinações, ele escolhe as mais promissoras), com os números, o prazo,
    referências de mercado e a URL de cada fonte. Uma combinação sem caso com fonte desta pesquisa fica **não
    verificada**.
  - **Caminhos:** com os dados e os precedentes, o Claude monta um caminho por objetivo: a aposta, as contas
    (existentes ou novas) com rede, país, nicho (um por conta), público, linha editorial, ritmo e estratégias do
    catálogo, o prazo até monetizar, a renda estimada (marcada como inferida sem precedente), quando o esforço se
    paga (um caminho sem rota realista até a renda não é proposto), os riscos e as
    evidências de cada afirmação (estudo, precedente ou inferido). Uma conta numa rede fora do catálogo ou de outra
    rede é descartada e aparece no card, assim como uma conta num país e rede em que o criador não alcança ou não
    ganha postando do país dele; o ritmo somado respeita os vídeos por semana informados.
  - **Pedir alteração:** cada caminho aceita um pedido em texto ("sem lives, só vídeos"), com buscas na web
    opcionais. O Claude muda só o que foi pedido, com os mesmos dados da análise, e o caminho novo passa pela mesma
    validação; a versão anterior fica em **Versões anteriores**, com o pedido. Um ajuste por análise de cada vez. Num
    caminho já escolhido, os planos das contas só mudam se ele for escolhido de novo.
  - **Escolher um caminho:** cada conta do caminho ganha um plano novo (as contas novas são cadastradas como
    **planejadas** até você preencher o @). A linha editorial vem do caminho e não muda: uma conta que já segue
    outro nicho fica de fora. Na fila, o Claude confere na web os requisitos atuais da rede e divide o caminho até a
    monetização em fases, cada uma com foco, conteúdo, ritmo, estratégias, prazo, ponto de checagem e marcos com
    números (seguidores, views em 30 dias ou marcados à mão), dizendo de onde veio cada número.
  - **Plano na conta:** a página da conta mostra a linha editorial, a fase atual aberta (as outras recolhidas, como
    concluídas ou próximas), os marcos com a origem do número e as versões do plano com as fontes. **Editar plano**
    muda público, linha editorial, ritmo, estratégias, prazos e metas dos marcos, e salva uma versão nova; nicho e
    mercado não mudam.
  - **Progressão:** cada medição registrada confere os marcos da fase atual (com a barra de quanto falta); um marco
    alcançado guarda a data e a medição que o comprovou. Os marcos que não dá para medir (entrar no programa, horas
    assistidas) são marcados à mão. Com todos os marcos, a fase termina e a próxima começa; na última, o plano fica
    concluído. Passado o prazo da fase sem os marcos, a conta mostra **Fora do previsto** com o ponto de checagem
    do plano. A lista de contas mostra o nicho e a fase de cada uma, e a página guarda o histórico do plano.
  - **Revisão:** **Revisar plano** (aberto sozinho quando a conta está fora do previsto), com um pedido opcional, põe
    na fila uma versão nova: o Claude recebe o plano atual com o progresso, as medições, o histórico e o pedido,
    pesquisa de novo os requisitos e casos parecidos, ajusta fases, ritmo, estratégias (inclusive as novas do
    catálogo), prazos e metas, e diz o que mudou com os números que motivaram. Nicho, mercado e linha editorial
    ficam; a versão anterior vai para o histórico.
- **Identidade das thumbs:** cada canal do YouTube (as redes com `thumbnail.md`) tem um estilo de thumb que todos
  os vídeos dele seguem: um modelo do catálogo (rosto e texto, antes e depois, montagem, objeto herói, confronto,
  explicador e cena encenada, tirados do estudo `docs/estudos/thumbs-dos-grandes-canais.md`), a fonte, as cores do texto,
  de realce e de destaque, o logo ou selo com a posição, uma thumb de referência que serve de inspiração e as notas do
  estilo. O card do canal mostra a prévia renderizada com um texto de exemplo, sem custo: com a pessoa da thumb de
  referência, recortada na fila, ou com uma silhueta. **Pesquisar o estilo** pede ao Claude, com busca na web, as
  thumbs dos canais que dão certo no nicho (do plano da conta) e nos mercados do canal; ele sugere modelo, fonte,
  cores e notas, com os precedentes e as páginas citadas (marcado como inferido quando não acha precedentes).
  **Usar sugestão** preenche o formulário para conferir e salvar.
- **Thumbs:** thumbs de vídeos longos do YouTube, no menu do topo. O pedido leva o vídeo (do acervo, por envio,
  que entra na pasta `thumbs/` do acervo, ou por link do YouTube), o canal (opcional: com ele, vale a identidade do
  canal; sem ele, um modelo de estilo, escolhido entre cards com a prévia renderizada de cada um), a thumb de
  referência (opcional, só para esse pedido), o título e as instruções. Na fila, o studio baixa o vídeo, transcreve o vídeo inteiro (legenda do YouTube ou Whisper), e o
  Claude vê folhas de contato do vídeo todo, a transcrição, o estilo e a referência para entender o assunto, o
  sentimento e o gancho e propor 3 variantes (texto, momentos da pessoa e, quando o vídeo mostra o objeto do
  assunto, o momento dele, que vira o fundo ou o objeto herói antes do acervo e dos bancos de imagens). Em volta de cada momento saem 5 quadros; os 3 mais
  nítidos vão ao Claude, que escolhe o melhor. A pessoa é recortada, e cada variante é montada no tamanho da rede
  (3840x2160 no YouTube), com uma miniatura. A página mostra as etapas ao vivo, as 3 variantes para escolher e
  baixar, o que o Claude entendeu e o histórico; uma etapa que falhou pode ser tentada de novo. A identidade é
  copiada no pedido: mudar o canal depois não altera thumbs já feitas. O card do canal tem o atalho **Nova thumb**.
  **Editar** troca o texto de uma variante ou o quadro de cada pessoa (entre os 3 mais nítidos guardados, ou tirados
  de outro momento digitado em `m:ss`), sem chamar a IA: na fila, recorta o que mudou e monta só aquela variante numa
  versão nova. **Pedir ao Claude** recebe um pedido livre ("mais dramático", "use o momento da risada"): o Claude
  revê o vídeo, a variante atual e o pedido e refaz o texto e os momentos, que seguem o mesmo caminho da edição.
- **Imagem por API:** quando o vídeo, o acervo e os bancos não têm o material de uma thumb, um modelo pago na nuvem
  gera a imagem (hoje o Nano Banana, do Google; a estrutura aceita outros). Liga em **Gerar imagens por API**, na
  Central, com a chave da API do Gemini em Chaves e contas. Cada imagem 2K custa de US$ 0,05 (Nano Banana 2.1) a
  US$ 0,13 (Pro) e entra nos custos do mês e no teto.
- **Recorte de pessoas:** tira o fundo de um quadro e deixa só a pessoa, com modelos abertos de uso comercial livre
  (BiRefNet, IS-Net, U²-Net, pelo `rembg`), na máquina, sem custo, no serviço `cutout`. O modelo e a GPU ou CPU são
  escolhidos pelo hardware de cada host (`CUTOUT_MODEL=auto`), e a tela de Configurações mostra a escolha. As imagens entram
  colando (Ctrl+V), arrastando ou escolhendo o arquivo e ficam no S3, em `thumbnails/channels/<conta>/`. Os modelos
  de estilo trazem no corpo as fontes da pesquisa que embasa as regras (`evidence: pesquisado`, com a data).
- **Teste de voz:** no menu **Voz**, o mesmo texto narrado pelo Qwen3-TTS local (Apache 2.0, na GPU, sem custo) e
  pela ElevenLabs Flash v2.5 (API, US$ 0,05 por mil caracteres, somado aos custos do mês), lado a lado, para escolher
  pelo ouvido a voz dos algoritmos narrados. A voz local é criada por uma descrição ("narrador grave e caloroso") ou
  clonada de um áudio de referência: um arquivo (WAV, MP3, OGG, FLAC, M4A ou WebM) ou uma gravação feita na hora pelo
  microfone do navegador (só numa página com https ou no localhost), lendo um texto pronto que já preenche a
  transcrição. A tela explica como gravar uma boa referência (10 a 20 s, áudio limpo, no tom desejado, com a
  transcrição exata). O áudio é convertido pelo FFmpeg para WAV mono e cortado em 20 s antes de ir para a ferramenta; a da ElevenLabs usa a chave e o ID de voz das Configurações. O
  pedido vai para a fila (urgente) e a página atualiza sozinha.
- **Despesas do mês:** o card **Despesas** do Dashboard mostra o total desde o dia 1 do mês (no fuso de `TZ`) contra
  o teto, uma linha por serviço pago (Claude, Google Gemini, ElevenLabs), com valor, chamadas e fatia do mês, o total
  do mês anterior e, recolhido, o valor por área (thumbs, estudos, Crescimento, teste de voz...). O menu do usuário
  mostra só o total, com a cor do teto e o link para o card. Atualiza sozinho a cada minuto. Despesas feitas com as
  mesmas chaves fora do studio não entram.
- **Acervo:** pastas de material reutilizável nas criações (memes, imagens, músicas, vídeos), para não buscar o
  mesmo arquivo de novo. Fica no S3, dentro da pasta do acervo no bucket. A página navega pelas
  pastas, cria pastas, envia vários arquivos de uma vez (um nome repetido ganha ` (2)`), renomeia, apaga e mostra a
  prévia de vídeos, imagens e áudios. Também dá para alimentar à mão: um arquivo copiado direto na pasta (a do
  versitygw em `S3_DATA_DIR/<bucket>/<pasta do acervo>/`) aparece sozinho.
  - **Ficha:** cada vídeo, imagem ou áudio tem uma ficha com título, descrição, tags, fala transcrita e os dados
    técnicos (duração, resolução, tamanho), que os algoritmos vão usar para achar o material certo. O Claude preenche
    a ficha na fila: tira 4 quadros dos vídeos (a imagem inteira, nas imagens), transcreve até 60 s de fala com o
    Whisper (sem GPU, a ficha sai sem a fala) e descreve o que aparece, o sentimento e para que serve numa edição. Áudio sem fala ele não escuta: usa o
    nome e a pasta. Arquivos enviados pela página são descritos sozinhos; os que chegam direto na pasta aparecem como
    **sem ficha**, com o botão **Descrever** (nada é cobrado sem pedir). A página da ficha mostra o arquivo, deixa
    editar à mão e **Descrever de novo**. Renomear ou apagar pela página leva a ficha junto; um arquivo movido por
    fora aparece como novo. O custo entra nas despesas do mês.
  - **Momentos:** um vídeo com mais de 1 minuto ganha uma lista de trechos (início, fim, título, descrição e tags),
    para um algoritmo usar só a parte certa. O Claude vê folhas de contato: 12 quadros por folha, com o tempo escrito
    em cada um, um a cada 5 s (o intervalo cresce em vídeos longos, até 30 folhas). Vídeos de até 10 minutos ganham
    os momentos junto com a ficha; os mais longos, só pelo botão **Marcar momentos** da ficha (até cerca de US$ 0,01
    por vídeo com o Haiku). Clicar num momento leva o player até ele. **Descrever de novo** refaz os momentos só dos
    vídeos de até 10 minutos.
  - **Busca:** uma caixa no topo procura nas fichas prontas (título, descrição, tags, fala e momentos) com a busca de
    texto do Postgres em português, sem acento e sem plural, e a sintaxe de buscador (`luta chefe`, `"tela verde"`,
    `meme -gato`), sem custo. Filtros: tipo, formato (vertical, horizontal, quadrado), duração (até 10 s, até 1 min,
    mais) e onde (a pasta atual e as de dentro, ou o acervo inteiro). Cada resultado mostra a pasta e os momentos que
    bateram; clicar num momento abre a ficha com o player naquele trecho.
  - **Bancos de mídia:** a aba ao lado faz a mesma busca nos bancos ligados (só quando aberta). O vídeo toca no
    próprio card (sem som, ao passar o mouse ou tocar), direto do banco, com o crédito do autor e o link da página
    original; a aba escolhida continua aberta numa busca nova. **Trazer para o
    acervo** baixa o arquivo na fila para `<banco>/<busca>/<banco>-<id>.<ext>` e preenche a ficha; o id no nome evita
    baixar de novo (o resultado mostra "já no acervo").
  - **Trazer por link:** dentro de uma pasta, cole vários links (um por linha, até 50): o link direto de um arquivo
    ou a página onde ele aparece. O studio acha o vídeo, a imagem ou o áudio da página (tag `<video>`, `<audio>`,
    `<source>` ou as metas `og:`), baixa na fila para a pasta aberta e preenche a ficha; um arquivo que já está lá
    não é baixado de novo. Use só em sites que permitem baixar o que mostram, um link por vez (nada de raspar o
    site inteiro).
- **Cópia do S3 no WebDAV:** uma cópia de segurança de uma via de todos os arquivos do S3 numa pasta de um Nextcloud
  (ou outro WebDAV), configurada nas Configurações (endereço, usuário, senha e pasta). **Testar conexão** entra, cria
  a pasta e grava um arquivo de teste. Roda uma vez por dia, contado da última cópia completa: com o servidor
  desligado por dias, roda logo depois de ligar; uma rodada com falha tenta de novo em 1 h. **Sincronizar agora**
  roda na hora. Só envia o que é novo ou mudou (tamanho e ETag), cada arquivo com nome `.partial` até terminar, e
  retoma de onde parou se o servidor desligar no meio. O que sai do studio também sai da cópia (o histórico fica
  com o Nextcloud), mas nada é apagado se a listagem do S3 falhar; três falhas seguidas param a rodada.
- **Configurações:** chaves de APIs e contas (Anthropic, ElevenLabs, YouTube, WebDAV), idioma, país do criador e acervo,
  guardados no banco. Os segredos ficam cifrados com o `SECRET_KEY` e aparecem mascarados; testa a chave da Anthropic
  e o WebDAV. Um bloco recolhido mostra o que vem do `.env` desta máquina e se cada feature está ativa.
- **Modelos por tarefa:** cada tarefa do Claude tem o seu modelo, com os recomendados do estudo de custos
  (`docs/estudos/hardware-e-custos.md`): Sonnet nos cortes, nas thumbs e nos estudos, Haiku nas fichas do acervo e
  Opus nos planos de crescimento.
- **Fila de criação:** pedidos de vídeos e thumbs (à mão ou de automações) entram na fila sem gastar nada, com o
  custo estimado pela média das gerações e thumbs dos últimos 60 dias. Começam pela janela automática da Central
  (padrão das 1h às 7h, conferida ao ligar e a cada rodada, sem horário fixo), por **Processar agora** ou por
  **Urgente**, que passa na frente de tudo. A página **Fila** tem pausar e retomar e aprova de uma vez os roteiros
  que esperam aprovação.
- **Batch API:** estudos e revisões de plano vão pela Batch API, pela metade do preço dos tokens (costuma levar
  menos de 1 hora, até 24). Na Central dá para desligar ou mandar toda pesquisa (análises e planos novos do
  Crescimento) pela Batch. Esses jobs rodam numa fila própria do worker, sem travar as gerações.
- **Teto mensal:** um limite das despesas do mês na Central (recomendado US$ 30). O menu do usuário e o Dashboard
  mostram as despesas contra o teto, amarelo a partir de 80% e vermelho em 100%. No teto, as chamadas pagas param e os jobs
  esperam na fila, tentando de novo a cada 30 minutos, até subir o teto ou virar o mês; download, transcrição e
  render continuam.
- **GPU ocupada (um jogo aberto, por exemplo):** antes de carregar um modelo, a ferramenta confere a VRAM livre;
  sem espaço, ou se a CUDA ficar sem memória, o job volta para a fila e tenta de novo em 5 minutos, sem gastar
  tentativa e sem trocar para um modelo pior. O modelo de cada ferramenta é escolhido pelo tamanho da placa.
- **Central de modelos e parâmetros:** nas Configurações, um bloco recolhido por módulo (Claude, transcrição,
  recorte, vídeo, download). Cada campo tem um tooltip, cada opção um texto que aparece ao escolher (preço e para que
  serve) e o valor recomendado vem marcado. Os módulos de ferramenta mostram o que o Auto escolheu e por quê, e como
  fixar a escolha pelo `.env`.
- **Bancos de mídia:** nas Configurações, cadastro de APIs de busca de vídeos, imagens e áudios livres (Pexels,
  Pixabay...) só com dados: nome, chave (cifrada), onde a chave vai (cabeçalho ou URL) e, para cada tipo, a URL de
  busca e onde ficam o id, o link, a prévia (imagem e vídeo ou áudio leve), o título, o autor, o tamanho e a duração
  no JSON da resposta. Uma busca de teste
  mostra os resultados antes de salvar. **Preencher com o Claude:** com o nome, a chave e o link da documentação, o
  Claude (modelo dos estudos) lê a documentação e preenche o resto; o studio testa a busca e, se um tipo falhar,
  manda ao Claude uma resposta real da API para ele corrigir os caminhos.
- **Estratégias editáveis pelo site:** criar, editar (com prévia do markdown), apagar, importar e exportar no formato
  `SKILL.md` (`name` e `description` no cabeçalho). A página grava os arquivos em `src/content/`; para guardar no
  git, faça commit.
- **Página com login:** uma senha só (`STUDIO_PASSWORD`), cookie assinado por 30 dias. Tema claro e escuro, escolhido
  no menu do usuário, que também tem as Configurações e o Sair.

### Algoritmos

- **Corte de vídeo (`corte`):** recebe o link de um vídeo longo do YouTube e instruções opcionais. Baixa o vídeo,
  transcreve (legenda automática do YouTube com tempo por palavra; sem legenda, Whisper), e o Claude escolhe de 1 a 4
  trechos, o texto da tela, a legenda do post e as hashtags, seguindo a rede e a estratégia. A duração da rede é um
  alvo com margem de 15%, para o corte não perder o fim de uma frase. As bordas dos trechos são ajustadas às palavras
  reais, sem invadir a palavra vizinha, e um trecho do Claude que pare no meio da frase é estendido até o ponto final
  (até 4 s). Depois da aprovação, monta o vídeo vertical 1080x1920 com legendas palavra por
  palavra, volume normalizado (-14 LUFS) e controle de qualidade. Numa revisão, os trechos que não mudaram são
  copiados da versão anterior, para as bordas não "andarem".
  - **Acelerar:** de 1x a 2x, sem afinar a voz. As legendas acompanham, e o Claude escolhe mais conteúdo do original
    para o vídeo acelerado caber na duração da rede.
  - **Limpar silêncios:** corta as pausas longas entre as falas, pelo tempo de cada palavra da transcrição, com uma
    folga curta nas bordas. Níveis Leve (pausas acima de 1 s), Médio (0,6 s), Forte (0,35 s) ou Personalizado. Com a
    legenda automática do YouTube, o tempo das palavras é menos preciso que o do Whisper. O silêncio sai antes da
    aceleração.

## Como usar

### Requisitos

Fedora, Debian/Ubuntu ou Windows com WSL2 (a distro é sua; o studio roda dentro dela, como em qualquer Linux, sem o
Docker Desktop). Só o `git` para clonar: o resto o instalador põe.

### Instalação

```bash
git clone <repositório> ~/astroverso-studio
cd ~/astroverso-studio
./studio install
```

O `./studio install`:

1. **Motor de containers:** usa o `docker` que já responde. Se não houver, instala o **Podman** (com `podman-compose`
   e `podman-docker`) no Fedora ou o **Docker** (repositório oficial, com o plugin `compose`) no Debian/Ubuntu. No
   Podman, liga o `podman-restart` e o linger, para os containers voltarem no boot. No WSL2 é igual, dentro da
   distro; ela precisa do systemd (`systemd=true` na seção `[boot]` do `/etc/wsl.conf`), senão o instalador para e
   explica.
2. **GPU:** com o driver da NVIDIA respondendo (`nvidia-smi`), instala o NVIDIA Container Toolkit (no WSL2, o
   driver é o do Windows) e roda um container de teste. No Podman, liga o `nvidia-cdi-refresh` do toolkit, que refaz
   o CDI da GPU no boot e quando o driver muda. Só com o teste passando grava `STUDIO_GPU=nvidia` no `.env`; senão, o
   studio sobe na CPU. Placa NVIDIA sem driver não é corrigida sozinha (com Secure Boot, o driver pede aprovação no
   boot): o instalador avisa e você roda `./studio install` de novo depois de instalar o driver.
3. **`.env`:** na primeira vez, pergunta a senha da página (Enter gera uma), a porta, a pasta dos arquivos (S3,
   padrão `~/astroverso-studio/storage`) e a dos backups do banco (padrão `~/astroverso-studio/backups/db`), pega o
   fuso do sistema e gera as outras senhas. Recusa pastas em NTFS, FAT ou exFAT (como `/mnt/c` no WSL2). Numa
   reinstalação, mantém o `.env` e só acrescenta as variáveis novas do `.env.example`.
4. **Sobe tudo** e confere o `/health` e uma gravação no S3. No fim, mostra o endereço da página.

O instalador usa `sudo` para os pacotes; rode num terminal. Depois do login na página, preencha as
**Configurações**, a começar pela chave da Anthropic (https://console.anthropic.com → API Keys).

**WSL2:** o studio volta sozinho no boot se o Windows ligar a distro e o WSL não a desligar por ociosidade: uma
tarefa agendada do Windows no boot (sem exigir login) com `wsl.exe -d <distro> --exec /bin/sleep infinity`, e
`vmIdleTimeout=-1` na seção `[wsl2]` do `%USERPROFILE%\.wslconfig`.

### Comandos do dia a dia

`./studio` sem argumento lista os comandos. Ele inclui o `compose.gpu.yaml` quando o `.env` tem `STUDIO_GPU=nvidia`.

| Comando | O que faz |
|---|---|
| `./studio install` | Instala o que falta, cria o `.env`, testa a GPU e sobe tudo; rodar de novo é seguro |
| `./studio start` | Sobe tudo (banco, S3, backup e app) |
| `./studio stop` | Para tudo; os dados ficam (S3 em `S3_DATA_DIR`, banco no volume `db_data`) |
| `./studio restart` | Recria o app, relendo o `.env` |
| `./studio update` | `git pull`, refaz a imagem e recria o app |
| `./studio logs` | Acompanha os logs do app |
| `./studio status` | Mostra os containers e o `/health` |
| `./studio backup` | Faz um backup do banco agora |
| `./studio restore <arquivo>` | Restaura o banco de um backup (caminho ou nome em `BACKUP_DIR`), com confirmação; o app para enquanto isso |
| `./studio test` | Roda os testes do app e das ferramentas; com argumentos do pytest, só os do app |

### GPU NVIDIA para o Whisper

A transcrição roda na ferramenta `transcribe` (`tools/transcribe/`, com o faster-whisper), que só existe com GPU: sem ela, a transcrição fica
desligada (sem caminho pela CPU) e as Configurações dizem por quê. O `./studio install` prepara tudo, e o CDI se
refaz sozinho quando o driver muda. Os comandos que ele usa, para fazer à mão:

```bash
sudo dnf install nvidia-container-toolkit                   # ou o pacote da sua distribuição
sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker        # Docker
sudo systemctl enable --now nvidia-cdi-refresh.path nvidia-cdi-refresh.service            # Podman
docker run --rm --gpus all docker.io/library/ubuntu nvidia-smi   # deve listar a GPU
```

Depois, `STUDIO_GPU=nvidia` no `.env` e `./studio start` sobe o app e a ferramenta `transcribe` com a GPU.

Com `WHISPER_MODEL=auto` (o padrão), o serviço escolhe o modelo e a precisão pela VRAM total da placa, no primeiro
pedido, e mantém a escolha até reiniciar. Antes de carregar, confere se a VRAM livre cabe o modelo; se não couber
(um jogo aberto), o job espera na fila:

| Hardware | Escolha | Base |
|---|---|---|
| GPU com compute capability ≥ 7.0 e ≥ 5500 MB de VRAM | `large-v3` em `float16` | 4525 MB no benchmark do faster-whisper (large-v2, mesmo tamanho, RTX 3070 Ti), mais folga |
| GPU com ≥ 3500 MB | `large-v3` em `int8_float16` | 2926 MB no mesmo benchmark em `int8` |
| GPU com ≥ 2000 MB | `medium` em `int8_float16` | inferido (sem número publicado) |
| Menos de 2000 MB ou compute capability abaixo de 7.0 | desligado | — |

O `float16` e o `int8_float16` pedem compute capability ≥ 7.0 (documentação de quantização do CTranslate2). Fontes:
[README do faster-whisper](https://github.com/SYSTRAN/faster-whisper) e
[quantização do CTranslate2](https://opennmt.net/CTranslate2/quantization.html), lidas em 2026-12-02. O modelo fica
na VRAM entre os pedidos e é solto depois de 10 minutos parado. A página **Configurações** mostra a GPU e a escolha
do Whisper com o motivo.

O recorte de pessoas (ferramenta `cutout`) sobe sempre: usa a GPU quando ela existe e escolhe o modelo pela VRAM total da placa (e espera na fila se a livre não couber);
sem GPU, pela RAM livre (o BiRefNet na CPU chega a cerca de 7 GB de pico e 20 s por quadro; com pouca RAM, entram
modelos menores). Na GPU, o `birefnet-portrait` ocupou cerca de 9,2 GB numa RTX 5070 (o `onnxruntime` reserva o que
consegue) e recorta um quadro 1080p em cerca de 1 s.

O recorte de objetos (ferramenta `segment`) também sobe sempre: o Florence-2 acha o objeto pelo nome (em inglês) e o
SAM 2.1 recorta a máscara dentro da caixa. Com 4 GB ou mais de VRAM, usa o Florence-2-large com o
`sam2.1-hiera-large` (pico medido de 2,8 GB numa RTX 5070, em bfloat16; a reserva de 4 GB é folga, inferida); com
menos, ou sem GPU, o Florence-2-base com o `sam2.1-hiera-small` na CPU. Os modelos (MIT e Apache 2.0) são baixados do
Hugging Face na primeira vez e ficam no volume `segment_models`.

A edição e o upscale de imagem (ferramenta `imagegen`) só existem com GPU: sobem pelo `compose.gpu.yaml` e pedem uma
placa com 11 GB de VRAM ou mais (abaixo disso, ou sem GPU, a ferramenta responde que está desligada e as thumbs saem
sem harmonização). A edição usa o Qwen-Image-Edit-2509 (Apache 2.0) quantizado em 4 bits pelo Nunchaku (NVFP4 nas
placas Blackwell, INT4 nas anteriores), na versão Lightning de 8 passos: com o transformer em offload por camada e o
resto em offload sequencial, mediu 20 s por edição e 9,4 GB de pico numa RTX 5070. O 2511 do estudo ainda não tem
suporte no Nunchaku oficial (só em plugins do ComfyUI), por isso a 2509. O upscale usa o Real-ESRGAN x4plus (BSD),
carregado pelo `spandrel`. A geração usa o Z-Image-Turbo (Apache 2.0), também em 4 bits pelo Nunchaku, com 8 passos
e offload do modelo: mediu 13 s por imagem de 1344 x 768 e 7,9 GB de pico na mesma placa. Os modelos (cerca de 45 GB,
com os codificadores de texto Qwen2.5-VL e Qwen3) ficam no volume `imagegen_models`.

A voz local (ferramenta `tts`) também só existe com GPU, a partir de 6 GB de VRAM. Usa o Qwen3-TTS 1.7B (Apache 2.0)
em bf16, pelo pacote `qwen-tts`, sem flash-attn: mediu 4,5 GB de pico e cerca de 13 s para 10 s de fala numa RTX 5070
(a primeira chamada leva mais de um minuto, com o download e a carga). Os modelos (VoiceDesign e Base, cerca de 9 GB)
ficam no volume `tts_models`.

**Um modelo por vez na GPU:** a fila do app roda um job por vez e, antes de chamar uma ferramenta de GPU, pede às
outras que soltem o modelo (`POST /release`). Assim cada modelo tem a VRAM inteira, e só o que está trabalhando ocupa a
placa.

### Onde ficam os dados

| O quê | Onde |
|---|---|
| Arquivos (S3) | `S3_DATA_DIR`, uma pasta num disco Linux (padrão `./storage`). No WSL2, dentro da distro, nunca em `/mnt/<letra>` |
| Backups do banco | `BACKUP_DIR` (padrão `./backups/db`), os 30 mais novos |
| Banco | volume `db_data` do Docker/Podman, sem pasta para escolher |
| Trabalho (download, transcrição, render) | volume `work_data`; pode ser apagado com o app parado |

Para mudar o S3 de pasta, pare tudo, copie a pasta inteira (`cp -a`), troque o `S3_DATA_DIR` e suba de novo.

### `.env`

Só o que a máquina precisa para subir: login, banco, S3, pastas e os modelos de IA (que dependem do hardware).
Chaves de APIs e preferências ficam nas Configurações (a do Gemini, para o Nano Banana, sai do Google AI Studio). Numa instalação que ainda tem essas chaves no `.env`, o app
copia para o banco na subida o que ainda não estiver lá; depois disso, as linhas podem sair do `.env`.

| Variável | O que é |
|---|---|
| `STUDIO_PORT` | Porta da página |
| `STUDIO_GPU` | `nvidia` quando o teste do instalador passou (inclui o `compose.gpu.yaml`); `none` na CPU |
| `STUDIO_PASSWORD` | Senha de acesso à página |
| `SECRET_KEY` | Chave que assina o cookie de login e cifra os segredos das Configurações. Gere com `openssl rand -hex 32`. Trocar obriga a digitar os segredos de novo |
| `TZ` | Fuso dos horários, no formato `<região>/<cidade>` |
| `DATABASE_*` | Endereço, porta, nome, usuário e senha do Postgres |
| `S3_*` | Endereço, porta, bucket, chaves e pasta de dados do S3. A porta de `S3_ENDPOINT` é a mesma de `S3_PORT` |
| `BACKUP_DIR` | Pasta dos backups diários do banco |
| `TRANSCRIBE_URL` | Endereço da ferramenta `transcribe` (padrão `http://transcribe:8000`, na rede do compose) |
| `WHISPER_MODEL` | Modelo de transcrição do serviço: `auto` (pela VRAM) ou um modelo fixo (`small`, `medium`, `large-v3`...) |
| `DOWNLOAD_URL` | Endereço da ferramenta `download` (padrão `http://download:8000`) |
| `VIDEO_URL` | Endereço da ferramenta `video` (padrão `http://video:8000`, na rede do compose) |
| `CUTOUT_URL` | Endereço da ferramenta `cutout` (padrão `http://cutout:8000`, na rede do compose) |
| `CUTOUT_MODEL` | Modelo de recorte de pessoas do serviço: `auto` (pelo hardware) ou um modelo do `rembg` (`birefnet-portrait`, `birefnet-general-lite`, `isnet-general-use`, `u2net_human_seg`...) |
| `CUTOUT_DEVICE` | `auto` (GPU se houver), `cuda` ou `cpu` |
| `SEGMENT_URL` | Endereço da ferramenta `segment` (padrão `http://segment:8000`) |
| `TTS_URL` | Endereço da ferramenta `tts` (padrão `http://tts:8000`) |
| `IMAGEGEN_URL` | Endereço da ferramenta `imagegen` (padrão `http://imagegen:8000`) |
| `SEGMENT_DEVICE` | Recorte de objetos: `auto` (GPU se houver), `cuda` ou `cpu` |
| `WHISPER_COMPUTE_TYPE` | `auto` (pela tabela acima) ou um tipo do faster-whisper |
| `YOUTUBE_COOKIES_FILE` | Cookies do navegador, se o YouTube pedir login. Vazio na maioria dos casos |

## Como desenvolver

### Peças

- **`compose.yaml`:** `db` (Postgres), `s3` (versitygw no modo `posix`), o app (`studio`), o `backup` e as
  ferramentas que rodam também sem GPU (`cutout`, `segment`, `video` e `download`).
- **`compose.gpu.yaml`:** dá a GPU às ferramentas e sobe as que só existem com GPU (`transcribe`, `imagegen` e `tts`), no
  formato do Docker (`deploy.resources`, driver `nvidia`). O `podman-compose` converte para CDI
  (`nvidia.com/gpu=all`). O app não usa a GPU.
- **`tools/<capacidade>/`:** as ferramentas, um container por capacidade (transcrever, recortar...), cada um com o
  seu `Containerfile`, os seus testes e uma API HTTP pequena na rede interna do compose (sem porta no host). O app só
  chama a API; a escolha do modelo pelo hardware fica dentro da ferramenta, que é quem enxerga a GPU. Uma ferramenta
  não sabe nada do studio: não acessa o banco nem o S3, só o volume de trabalho.
  - Toda ferramenta responde `GET /health` no mesmo formato (`ready`, `tool`, `model`, `device`, `precision`,
    `reason`, `gpu`) e `POST /release` (solta o modelo da memória). Atende um pedido por vez (`KeepModel`) e solta a
    memória sozinha depois de 10 minutos parada. Os modelos baixados e o cache de compilação da CUDA
    (`CUDA_CACHE_PATH`) ficam num volume, para não refazer a cada atualização.
  - **`tools/transcribe/`:** faster-whisper com as bibliotecas CUDA do pip. `POST /transcribe` recebe o áudio e o
    idioma e devolve o modelo e as palavras com os tempos; sem GPU usável, responde 503.
  - **`tools/video/`:** FFmpeg estático (build GPL do BtbN, com libass e NVENC; com GPU, o render usa o
    `h264_nvenc`) e as fontes das legendas (Montserrat
    e DejaVu). `POST /run` recebe `ffmpeg` ou `ffprobe` com os argumentos e a pasta, e devolve o código de saída, o
    stdout e o stderr; recusa outros programas e caminhos fora de `/data/work`, o volume de trabalho que ela divide
    com o app (os vídeos nunca trafegam pela rede).
  - **`tools/download/`:** yt-dlp com o Deno (que ele usa para os desafios do YouTube) e um FFmpeg estático próprio
    para juntar vídeo e áudio. `POST /download` baixa até 1080p, preferindo H.264, numa pasta de `/data/work`, e
    devolve a ficha do vídeo (título, canal, duração, idioma, caminho e as faixas de legenda). O `./studio update`
    passa a data como `YTDLP_REFRESH`, o que refaz a camada do pip e pega o yt-dlp mais novo uma vez por dia.
  - **`tools/cutout/`:** `rembg` com o `onnxruntime-gpu`. `POST /cutout` recebe uma imagem e devolve o PNG com fundo
    transparente, no tamanho original. A tabela de escolha (`resolve_model.py`) tem o pico de memória de cada modelo
    na GPU e na CPU.
  - **`tools/segment/`:** torch e transformers, com o Florence-2 e o SAM 2.1 carregados juntos. `POST /segment`
    recebe uma imagem e o nome do objeto (`query`, em inglês) e devolve o PNG transparente cortado nas bordas do
    objeto (com a caixa em `X-Box`). Responde 422 quando o objeto ocupa 80% da imagem ou mais (a imagem inteira já é
    o objeto) e 404 quando a máscara sai minúscula ou em pedaços (menos de 35% da caixa).
  - **`tools/tts/`:** torch e `qwen-tts`. `POST /speak` recebe o texto, o idioma e a descrição da voz (VoiceDesign)
    ou um áudio de referência com a transcrição (Base, clonagem) e devolve um WAV.
  - **`tools/imagegen/`:** torch (CUDA 13), diffusers 0.36 e Nunchaku 1.2.0. `POST /edit` recebe uma ou mais imagens
    e o pedido e devolve a imagem editada no tamanho da primeira; `POST /generate` gera uma imagem pelo prompt
    (largura e altura em múltiplos de 16, até 1536); `POST /upscale` amplia 4x (com a transparência,
    se houver). Um modelo por vez no `ModelSlot`.
  - **Uma ferramenta nova:** uma pasta copiada do esqueleto de outra, o serviço no `compose.yaml` (ou no
    `compose.gpu.yaml`, se só existir com GPU), uma linha em `tools()` no `dependencies.py` e o cliente em
    `app/ai/` ou `app/lib/`.
- **`docs/estudos/`:** os estudos que embasam os planos de features (`thumbs-dos-grandes-canais.md`: o que as
  thumbs de canais grandes têm em comum e o plano de thumbs automáticas com IA local).
- **`db/backup.sh`:** o serviço `backup` (mesma imagem do Postgres, então o `pg_dump` tem a versão do servidor). Sem
  argumento, fica em laço: faz o dump quando o mais novo de `/backups` tem mais de 24 h e apaga os que passam de 30;
  `now` faz um na hora.
- **`scripts/install.sh`:** o `./studio install`. Uma função por etapa (motor, GPU, `.env`, subida); cada distro é
  um caso no `case` de `distro`.
- **`studio`:** os comandos do projeto, como os scripts do `package.json`. Um comando novo é um caso a mais no
  `case` e uma linha na ajuda e na tabela de **Comandos do dia a dia**.
- **`src/`:** o app (FastAPI). `Containerfile` só com o Python e as dependências do app (cerca de 310 MB): o FFmpeg,
  o yt-dlp, a CUDA e os modelos ficam nas ferramentas. A imagem de teste instala o FFmpeg do `apt` para os testes de
  render rodarem de verdade.
- **`src/content/`:** o conteúdo editável, versionado no git:
  - `algorithms/<algoritmo>/*.md`: os prompts de cada algoritmo;
  - `networks/<rede>/network.md`: formato, duração, legenda, hashtags e preset de legenda da rede, mais a orientação
    para a IA no corpo;
  - `networks/<rede>/strategies/*.md`: uma estratégia por arquivo, com `name` e `description` no cabeçalho e o texto
    no corpo;
  - `subtitles/*.md`: um preset de legenda por arquivo (fonte, tamanho, cores, palavras por vez);
  - `thumbnails/styles/*.md`: um modelo de estilo de thumb por arquivo: `title`, `description`, `algorithms` (os
    algoritmos de thumb que entendem o layout; hoje só `quadros`), `font`, `composition`, `evidence`, as cores padrão
    e o layout no cabeçalho, e as regras para o Claude no corpo; `thumbnails/fonts/`: as fontes livres (OFL), com a
    licença de cada uma; `thumbnails/analyze.md`, `thumbnails/pick.md` e `thumbnails/revise.md`: os prompts da
    análise do vídeo, da escolha dos quadros e da alteração de uma variante; `thumbnails/suggest_style.md`: o da
    pesquisa do estilo de um canal;
  - `networks/<rede>/thumbnail.md`: tamanho, peso e formatos da thumb da rede, com as fontes no corpo. Só as redes
    com esse arquivo têm identidade de thumb;
  - `studies/<visão>.md`: o prompt de cada visão de estudo, com `name` e `description` no cabeçalho, mais o que dá
    para estudar: `subjects` (uma lista) ou `options: countries` (todos os países) com `default` (os já marcados) e,
    se quiser, `parameters` (os padrões dos números da tela) e `weights` (os pesos das sub-notas);
    `studies/countries_value.md`: o prompt da etapa de comparação de valor dos Países; `studies/topics_network.md` e
    `studies/topics_value.md`: as etapas por rede e do valor das categorias dos Assuntos (`options: networks` faz a
    tela listar as redes; `default_country`, o país que vem marcado);
    `studies/scale.md`: as faixas da nota para cada nível, iguais para todas as visões.
  - `money_first.md`: o critério "dinheiro primeiro" (crescimento só vale se um dia virar renda), somado ao prompt
    de todos os estudos e de todas as etapas do Crescimento;
  - `growth/analysis.md`: os prazos para um estudo ser considerado velho (`stale_days`), quantas combinações e
    assuntos entram no contexto e os padrões da tela; `growth/goals/*.md`: um objetivo por arquivo, com `name`,
    `description` e `order` no cabeçalho e no corpo o que o caminho prioriza; `growth/precedents.md` e
    `growth/paths.md`: os prompts das etapas de precedentes e de caminhos; `growth/revise_path.md`: o que se soma ao
    prompt dos caminhos num pedido de alteração; `growth/plan.md`: o prompt das fases do
    plano de uma conta; `growth/revise.md`: o que se soma a ele numa revisão.
  - `acervo/describe.md`: o prompt da ficha de um arquivo do acervo; `acervo/moments.md`: o dos momentos de um vídeo.
  - `media_providers/assist.md`: o prompt que preenche o cadastro de um banco de mídia a partir da documentação.

### Camadas do app

- **`app/config.py`:** o único lugar que lê variáveis de ambiente, só com o que a máquina precisa para subir. Toda
  variável nova entra também no `.env.example`. Chaves e preferências vão para o catálogo de
  `services/settings/catalog.py` e o `StudioSettings`, e são lidas com `studio_settings()` (cache de 30 s). Um grupo
  com `central=True` vai para a Central de modelos e parâmetros (com `tool=` mostra a escolha da ferramenta); um campo
  com `choices` (`Choice(valor, ajuda)`) vira uma lista que só aceita as opções do catálogo, e o recomendado é o
  padrão do `StudioSettings`.
- **`app/models/`:** as tabelas (SQLAlchemy), só dados. `Generation` é um pedido; `Output` é o resultado dele para
  uma rede; `OutputVersion` guarda cada versão do roteiro com a estratégia usada e o vídeo; `Job` é a fila de
  etapas, com `payload` (JSONB) para o que a etapa precisar, como o link de um download; `Event` é o histórico mostrado na página; `LlmCall` é o custo
  de cada chamada à IA. `MirrorFile` é um arquivo do S3 já copiado no WebDAV (chave, tamanho e ETag) e `MirrorRun`
  é uma rodada da cópia. `Account` é uma conta numa rede, com os mercados-alvo; `AccountMetric` é uma medição dela,
  com `source` (`manual` hoje) e `data` para o que cada rede tiver a mais. `Study` é um estudo de uma visão (e de um
  país, quando a visão pede), com o prompt usado, as fontes, os dados coletados das fontes diretas (`signals`) e o
  custo; `StudyItem` é um item dele, com uma linha por
  assunto, para dar para comparar as notas ao longo do tempo. `Category` é a base global de categorias, com a mãe em
  `parent_id` (dois níveis); um item de Assuntos aponta para a sua subcategoria com `category_id`. `GrowthAnalysis` é uma análise de crescimento, com os objetivos,
  os parâmetros, a cópia dos dados usados (`context`) e o caminho escolhido. `AccountPlan` é uma versão do plano de
  uma conta: a linha editorial (país, nicho, público, linha, ritmo, estratégias), as fases com os marcos (JSONB), a
  fase atual e a situação (`DRAFTING`, `ACTIVE`, `SUPERSEDED`, `FAILED`); só uma fica ativa. `Account.planned` marca
  uma conta sugerida que ainda não existe na rede. `AccountEvent` é o histórico do plano de uma conta (marco
  alcançado, fase concluída, plano concluído). `MediaItem` é a ficha de um arquivo do acervo, ligada pelo caminho
  dentro da pasta do acervo, com a situação da descrição (`PENDING`, `DESCRIBING`, `DONE`, `FAILED`) e os momentos
  dos vídeos longos (`moments`, JSONB). `Setting` é uma configuração da tela (chave e valor; os segredos cifrados). `MediaProvider` é um banco
  de mídia: a chave cifrada, como ela vai na requisição e o mapeamento de cada tipo (`kinds`, JSONB). `Thumbnail` é
  um pedido de thumb: canal, geração e resultado opcionais (estes dois para a integração futura com vídeos longos),
  algoritmo, origem, a cópia da identidade (`look`), a análise do Claude e os quadros escolhidos (`analysis`), o
  histórico e o custo; `ThumbnailVersion` guarda as variantes de cada versão (texto, quadros, pessoas recortadas,
  imagem e miniatura) e a escolhida.
- **`migrations/`:** migrações do Alembic, aplicadas sozinhas quando o app sobe. Depois de mudar um model, gere uma
  nova com `alembic revision --autogenerate -m "<o que mudou>"` (dentro da imagem de teste) e revise o arquivo.
- **`app/lib/`:** integração com o que é de fora e não é IA. Recebe parâmetros e devolve resultados, sem conhecer
  models nem services. Cada operação é uma classe com `execute`.
  - **`lib/database`:** abre sessões e aplica as migrações.
  - **`lib/crypto`:** cifra e decifra textos com uma chave (`EncryptText`, `DecryptText`).
  - **`lib/s3`:** garante o bucket, envia, baixa, lê (com faixa de bytes, para o player) e apaga objetos; lista uma
    pasta, cria pasta e move ou apaga uma pasta inteira (`ListFolder`, `CreateFolder`, `MoveTree`, `DeleteTree`);
    lista o bucket inteiro com tamanho e ETag (`ListObjects`).
  - **`lib/youtube`:** baixa o vídeo pela ferramenta `download` (`DownloadVideo`, que manda o conteúdo do arquivo de
    cookies no pedido), pega as legendas do YouTube com tempo por palavra, e
    lê pela YouTube Data API os vídeos mais populares de um país (`FetchPopularVideos`) e os mais vistos de uma busca
    no país nos últimos meses (`SearchVideos`).
  - **`lib/ffmpeg`:** mede vídeos, extrai o áudio, monta o corte vertical 1080x1920 (layouts `crop`, `fit_blur`,
    `split` ou `auto`), queima as legendas ASS palavra por palavra, normaliza o volume e confere a qualidade; tira
    quadros em tempos escolhidos (`ExtractFrames`), monta folhas de contato 4x3 com o tempo em cada quadro
    (`BuildContactSheets`) e extrai o áudio com limite de duração. O render comprime com o codificador escolhido na
    Central (`encoders.py`: `h264_nvenc` ou `libx264`, os dois em H.264 yuv420p com teto de 10 Mb/s). Os comandos passam por `run_command` e `run_tool`,
    que usam o executor da vez (`runner.py`): o da ferramenta `video` no app (`VideoToolRunner`) ou o local nos testes
    (`LocalRunner`).
  - **`lib/webdav`:** cria pastas, envia, lista uma pasta (`PROPFIND`), move (com ou sem sobrescrever), apaga e testa
    a conexão. Usado só pela cópia do S3.
  - **`lib/media_providers`:** busca genérica numa API de mídia a partir de um `ProviderSpec` (URL com `{query}`,
    `{page}` e `{per_page}`, chave no cabeçalho ou na URL) e lê cada resultado pelos caminhos do mapeamento com
    `read_path`: ponto entre chaves e colchetes nas listas (`[0]`, `[first]`, `[best]`, a maior resolução até 1920 px,
    e `[smallest]`, a menor; os três últimos também num objeto de qualidades, como `videos.[best].url`).
    `FetchProviderSample` traz uma resposta real resumida (2 itens por lista), usada para corrigir o mapeamento;
    `DownloadMedia` baixa um arquivo em partes (até 2 GB).
  - **`lib/web_media`:** `FindPageMedia` abre um link e devolve o arquivo de mídia: o próprio link, se ele já for
    um arquivo, ou o primeiro vídeo, áudio ou meta `og:` da página (lê até 2 MB do HTML).
  - **`lib/thumbnail`:** monta uma imagem a partir de camadas genéricas (`PictureLayer` com cobrir ou caber, desfoque,
    escurecer e contorno; `GradientLayer`; `TextLayer` com palavras em realce, contorno e sombra, que acha o maior
    tamanho que cabe na caixa e quebra as linhas com `FitText`; `ShapeLayer` com seta, círculo e linha), em
    coordenadas de 0 a 1 para servir a qualquer tamanho. `EncodeJpeg` baixa a qualidade até caber no limite e
    `DrawSilhouette` desenha a silhueta das prévias. Não conhece estilos nem algoritmos.
  - **`lib/storage.py`:** `ObjectStream` e `FolderEntry`, os tipos que o S3 e o WebDAV devolvem iguais.
  - **`lib/media.py`:** `Word` e `Segment`, os tipos que circulam entre `lib/` e `ai/`.
  - **`lib/content`:** lê e grava os `.md` com cabeçalho (frontmatter).
  - **`lib/hardware`:** a RAM livre (`/proc/meminfo`, limitada pelo cgroup do container) e os núcleos de CPU
    disponíveis para o processo. A GPU quem enxerga são as ferramentas.
  - **`lib/tools`:** o catálogo de ferramentas. `Tool` (nome, rótulo, endereço, se usa GPU); `CheckTool` lê o
    `/health` de uma ferramenta (ou diz que está fora do ar); `TakeGpu` pede às outras ferramentas de GPU que soltem
    o modelo antes de usar uma.
  - **`lib/backups`:** acha o backup mais novo da pasta (nome, tamanho e data).
  - **`lib/countries`:** a lista de países (código ISO 3166 e nome em português) usada nos mercados-alvo.
  - **`lib/trends`:** lê os feeds públicos do Google Trends (buscas em alta do país, com o volume e as notícias) e do
    Google Notícias (manchetes da edição do país e a busca de um termo nela, `FetchNewsSearch`; países sem edição
    ficam sem manchetes) e a API de visualizações da
    Wikipedia (artigos mais lidos no país, do dia mais recente disponível).
- **`app/ai/`:** tudo que é IA, com a mesma regra da `lib/`.
  - **`ai/claude`:** uma chamada que devolve JSON validado por um model Pydantic, com o uso de tokens e o custo.
    Com `WebSearch`, o Claude pesquisa na web (`web_search` da API, com limite de buscas e país opcional) e, com
    `max_pages`, lê páginas inteiras que a busca achou (`web_fetch`, sem taxa por uso, só os tokens, com limite de
    tokens por página). A chamada continua sozinha quando a API pausa a resposta e devolve as páginas vistas. Aceita
    imagens (`ImageInput`), enviadas antes do texto. O desvio para outro modelo numa recusa (`fallbacks`) só vai
    nos modelos que o aceitam (Fable, Opus 5 e 5.5, Sonnet 5.5); o Haiku não tem. O prompt de sistema vai com
    `cache_control` (cache de 5 minutos): chamadas seguidas da mesma etapa (estudos, fichas do acervo, análises das
    thumbs) e as continuações de uma busca na web leem o prefixo do cache, a 5% da entrada no Opus e no Sonnet e a
    10% no Haiku; gravar custa 1,25x. Os tokens gravados e lidos entram no custo e ficam em `llm_calls`. O que muda
    a cada chamada vai na mensagem do usuário, nunca no sistema, para não quebrar o cache. Com `batch=True`, manda
    o pedido pela Batch API e espera o fim (consulta a cada 30 s, cancela depois de 25 h); o custo dos tokens cai
    pela metade e a chamada fica marcada em `llm_calls.batch`.
  - **`ai/transcribe`:** cliente da ferramenta `transcribe`. `TranscribeAudio` pede a vez da GPU, manda o áudio e
    devolve o modelo usado e as palavras com os tempos; com a ferramenta fora do ar ou sem GPU, lança
    `TranscriptionUnavailable`.
  - **`ai/cutout`:** cliente da ferramenta `cutout`. `RemoveBackground` pede a vez da GPU, manda a imagem e devolve a
    pessoa cortada nas bordas com a fração da imagem que ela ocupa.
  - **`ai/tts`:** `LocalVoice` (cliente da ferramenta `tts`, pede a vez da GPU) e `ElevenLabsVoice` (API da
    ElevenLabs, devolve o áudio, os caracteres e o custo). Sem a voz disponível, lançam `VoiceUnavailable`.
  - **`ai/imagegen`:** clientes da ferramenta `imagegen`: `EditImage`, `GenerateImage` e `UpscaleImage`, que pedem a vez da GPU.
  - **`ai/image_api`:** geração de imagens por APIs pagas, trocáveis. Todo cliente segue o contrato `ImageApi`
    (`execute(ImageApiRequest)` com prompt, imagens de referência, proporção e tamanho, devolvendo `ImageApiResult`
    com a imagem, o modelo e o custo) e entra no `IMAGE_APIS` (`catalog.py`), com o rótulo, os modelos e como
    montar o cliente; o `image_api()` de `dependencies.py` monta o escolhido nas Configurações com a chave dele. Hoje
    há um item, o Nano Banana (`GeminiImages`), pela API Interactions do Gemini (`gemini-nano-banana-2.1` por
    padrão). Preço por imagem 2K: 2.1 US$ 0,0504, 2 US$ 0,101, Pro US$ 0,134
    ([preços do Gemini](https://ai.google.dev/gemini-api/docs/pricing), dezembro de 2026). Uma API nova é um
    cliente com o mesmo contrato, uma linha no catálogo e a chave nas Configurações.
    Com a ferramenta desligada ou fora do ar, lançam `ImagegenUnavailable`.
  - **`ai/segment`:** cliente da ferramenta `segment`. `SegmentObjects` pede a vez da GPU e devolve o objeto
    recortado, ou `None` quando a ferramenta não conseguiu recortar.

- **`app/controllers/`:** rotas por área. Recebem a requisição, chamam um service e renderizam uma view. Sem regra de
  negócio. `require_login.py` protege tudo, menos `/login`, `/static` e `/health` (pedidos do htmx recebem
  `HX-Redirect`). `require_tools.py` liga uma feature às ferramentas de que ela precisa (`require_tools("generations")`
  nas `dependencies` do router); sem elas, o tratador do `main.py` mostra `tools/required.html` (ou só um aviso, nos
  pedidos do htmx) com status 503.
- **`app/views/`:** templates Jinja2. `layout.html` tem o menu do topo (os itens ficam na lista `links` no começo do
  arquivo; Nova geração abre pelo botão da página de Gerações; `/` é o Dashboard) e o menu do usuário no avatar;
  `macros.html` tem `icon()` (põe a classe direto no SVG, como o Tabler espera) e `state_badge()`; `icons/` guarda só
  os SVGs usados (Tabler Icons), sem classe.
- **`app/static/`:** `css/studio.css`, `img/brand/` (logo) e `vendor/` com Tabler, htmx e Alpine.js versionados, sem
  build. Os templates apontam para eles com `static_url()`, que põe um hash do arquivo no endereço: um arquivo
  alterado chega ao navegador sem precisar limpar o cache.
- **`app/dependencies.py`:** monta as peças de `lib/` e `ai/` com as configurações (cliente do S3, Claude, as ferramentas e o catálogo `tools()`,
  YouTube). Nos testes, é aqui que se troca uma peça por uma falsa.
- **`app/services/<domínio>/`:** as regras do studio, uma classe por feature com um método `execute`.
  - **`services/tools`:** `FEATURES` diz de quais ferramentas cada feature precisa; `CheckToolsOnStartup` confere o
    `/health` delas na subida (com tentativas por até ~30 s) e guarda em `TOOLS_STATE` até reiniciar;
    `FindMissingTools` diz o que falta para uma feature.
  - **`voice`:** o teste de voz: `RequestVoiceTest` guarda o áudio de referência no S3 (`voz-teste/<job>/`) e põe o
    job `voice_test` na fila; `RunVoiceTest` gera cada voz pedida e grava o resultado no `payload` do job (o custo
    da ElevenLabs entra em `llm_calls`); `ListVoiceTests` mostra os 10 últimos.
  - **`catalog`:** lê redes, estratégias e presets de legenda de `content/`.
  - **`settings`:** o catálogo das Configurações, lê (com cache) e grava no banco, cifrando os segredos, e copia do
    `.env` o que ainda não está lá.
  - **`media_providers`:** cadastra, valida, apaga e testa os bancos de mídia, monta o `ProviderSpec` de cada um e
    sugere o cadastro com o Claude (`SuggestMediaProvider`: lê a documentação, testa e corrige com uma amostra).
  - **`accounts`:** cria, edita e arquiva contas (a rede precisa existir em `content/` e os mercados na lista de
    países) e registra medições.
  - **`studies`:** põe um estudo na fila (um por visão de cada vez) com o que foi marcado e os parâmetros, roda a
    pesquisa com o medidor da visão (`MeasureNetworks`, uma chamada; `MeasureCountries`, a comparação de valor e um
    perfil por país; `MeasureTopics`, em alta no país, em cada rede e o valor das categorias; `MeasureNiche`, a
    identificação do nicho, a escolha dos países quando pedida e uma pesquisa por país, pedida por
    `RequestNicheStudy`; `ReadPosting` lê o "postar daqui" para Países e nicho) e grava os itens,
    com o nível tirado da nota pela escala de `content/studies/scale.md`. Os números da tela de cada visão estão em
    `VIEW_SPECS` e `NUMBER_PARAMETERS`. Nas visões que copiam (`carries_unselected`), o que não foi marcado é copiado
    do estudo atual com `measured_in_study_id` apontando para o estudo em que foi medido: nas métricas ao longo do
    tempo, só entram os itens com esse campo vazio. Lista o histórico e acha o estudo atual (por país, nas visões
    com `needs_country`).
  - **`categories`:** a base de categorias: `ListCategories` lista as subcategorias (as que não são mãe de outra),
    `GroupCategoryOverviews` junta as subcategorias por categoria para a tela, `ResolveCategory` acha a categoria
    pelo identificador ou cria uma nova, e
    `RankCategoryCombinations` monta as combinações de país e rede de cada uma com os estudos atuais e os de nicho.
  - **`growth`:** põe uma análise de crescimento na fila (uma de cada vez) e roda as duas etapas, cada uma um job
    (uma falha não refaz a anterior): `growth.precedents` monta o contexto (`BuildGrowthContext`, com os avisos de
    estudo faltando ou velho) e pesquisa os precedentes (`FindPrecedents`); `growth.paths` monta os caminhos
    (`DraftPaths`), validando contas, redes, países e estratégias contra o catálogo (`ValidatePath`).
    `RequestPathRevision` marca o caminho e põe um job `growth.revise_path`, que `ReviseGrowthPath` roda sem mexer na
    situação da análise. `ChooseGrowthPath` cria as
    versões dos planos e põe um job `growth.plan` para cada uma; `DraftAccountPlan` monta as fases e ativa a versão;
    `EditAccountPlan` salva uma edição à mão como versão nova; `RequestPlanRevision` põe uma revisão na fila (uma
    por conta de cada vez), que o mesmo `DraftAccountPlan` monta. `AdvanceAccountPlan` marca os marcos pela última
    medição e avança as fases (roda depois de cada medição, de cada marco manual e quando uma versão é ativada);
    `DescribePlanProgress` calcula o prazo da fase, o aviso de fora do previsto e o histórico, sem gravar nada.
  - **`generations`:** cria uma geração (valida os campos do algoritmo e as estratégias e põe a primeira etapa na fila),
    transforma o formulário em destinos (`BuildTargets`), lê e atualiza os parâmetros do algoritmo
    (`ReadParameters`, `UpdateParameters`), lista com filtros e apaga o original.
  - **`outputs`:** aprovar (com edição, que vira uma nova versão), pedir outro roteiro ou uma alteração, renderizar de
    novo, cancelar, tentar de novo, abrir o vídeo e montar o nome do arquivo.
  - **`strategies`:** salva, apaga, importa e exporta estratégias como `.md` e gera a prévia do markdown (HTML do
    texto é escapado).
  - **`settings`:** monta o resumo da página de configurações.
  - **`mirror`:** a cópia do S3 no WebDAV. `PickMirrorRun` acha a rodada pedida ou cria uma quando a última cópia
    completa passou de 24 h (e a última tentativa, de 1 h); `MirrorS3ToWebdav` faz a rodada e grava cada arquivo
    copiado na hora; `QueueMirrorRun` é o **Sincronizar agora**; `ResumeInterruptedMirror` devolve para a fila a
    rodada que o desligamento interrompeu; `CheckMirrorConnection` é o **Testar conexão**.
  - **`acervo`:** lista, cria pasta, envia, renomeia, apaga e abre arquivos do acervo no S3, pelas operações que
    `dependencies.acervo_storage()` monta. Os caminhos
    são limpos (`..` e barras no nome são recusados) e nada é sobrescrito. `RequestDescription` cria a ficha
    pendente e põe um job `acervo.describe` na fila (só vídeo, imagem e áudio; um arquivo já na fila é pulado);
    `DescribeMediaItem` baixa o arquivo para a pasta de trabalho, mede, tira os quadros, transcreve e chama o Claude
    com o prompt de `content/acervo/describe.md`; `SaveMediaDetails` grava a edição à mão. Renomear e apagar
    atualizam as fichas pelo caminho (a pasta inteira, quando é uma pasta). `FindMoments` monta as folhas de contato
    e pede os momentos (prompt `content/acervo/moments.md`), descartando trechos fora do vídeo ou com menos de 1 s;
    `RequestMoments` põe um job `acervo.moments` na fila (`MarkMoments`). Os limites (1 minuto, 10 minutos
    automáticos, 5 s entre quadros, 30 folhas) estão em `find_moments.py`. `SearchAcervo` busca nas fichas (SQL com
    `websearch_to_tsquery` e `unaccent`) e devolve os momentos que bateram; `SearchMediaProviders` busca nos bancos
    ligados e marca o que já está no acervo; `ImportFromProvider` cria a ficha pendente e um job `acervo.import`, e
    `ImportMediaFile` baixa, guarda no acervo e pede a ficha. Os algoritmos usam os mesmos services.
  - **`jobs`**, **`events`**, **`costs`:** fila, histórico e custo das chamadas pagas (`MonthSpend` soma o mês para
    o teto; `MonthExpenses` separa por serviço e por área para o Dashboard). Toda chamada paga grava uma linha em
    `llm_calls` com o modelo e o custo; o serviço sai do modelo pelo `PAID_SERVICES` (`paid_services.py`).
- **`app/algorithms/`:** os algoritmos de geração. `base.py` define o contrato: campos do formulário, etapas de
  preparação (uma vez por geração), a etapa de roteiro, as etapas de render (uma vez por rede), o template que mostra
  o roteiro (`views/algorithms/<nome>/plan.html`), o editor que aplica as edições da página e os parâmetros
  (`Parameter`: `number`, ou `choice` com a opção `Personalizado`), que a interface monta sozinha
  (`views/generations/_parameters.html`) e as etapas leem de `generation.parameters`. Cada etapa é uma
  classe com `name`, `label` e `execute(context)`, que devolve a mensagem do histórico; `StepFailed` encerra sem novas
  tentativas.
- **`app/algorithms/thumbnails/`:** os algoritmos de thumb, separados dos de vídeo. Um `ThumbnailAlgorithm` tem um
  `ThumbnailLayout`, que recebe a identidade resolvida (`ThumbnailLook`) e o material (`ThumbnailMaterial`: texto,
  pessoas recortadas e quadros) e devolve as camadas do `lib/thumbnail`. As peças comuns a todos ficam em
  `shared/`: `ResolveLook` (estilo + identidade do canal + fonte + logo e referência do S3), `BuildBackground`,
  `BuildPerson`, `BuildHeadline` (`*palavra*` sai na cor de realce), `BuildLogo` e `CutoutPeople` (recorta os quadros
  e descarta máscara vazia ou do quadro inteiro), além do material de exemplo das prévias, `SharpestFrames` e
  `StoreTakeOptions` (os 3 quadros mais nítidos de um momento, guardados com miniatura), `BriefVideo` (folhas de
  contato, estilo, notas e transcrição para o Claude), `PlanRevision` (refaz o plano de uma variante), `CutoutTake`,
  `RenderVariant` (monta uma variante no tamanho da rede) e `SaveVersion` (grava a versão). Cada algoritmo tem uma
  lista de etapas (`ThumbnailStep`, com `name`, `label` e `execute(context)`, em que `context.payload` traz os dados
  do job); as comuns ficam em `shared/steps/`: `FetchSource`, `TranscribeVideo`, `AnalyzeVideo`, `PickTakes` e
  `CutoutTakes`. O `PickTakes` também escolhe, pra toda variante de um só momento, um quadro distante do vídeo pra
  servir de fundo desfocado, sem repetir o quadro de onde a pessoa foi recortada. O `quadros` usa as cinco e termina
  com `ComposeVariants`, que monta com quadros do vídeo (ou uma imagem do acervo como fundo na montagem — só então a
  seta de destaque aparece, apontando pra ela), com uma classe por composição em `quadros/compositions/`. O estilo diz
  se o texto é obrigatório, opcional (pelo menos uma das 3 variantes sai sem texto) ou nenhum (`text:`), se a
  composição busca uma imagem no acervo (`background: acervo`) e que gráfico leva (`label:`: selo, rótulo em fita,
  contador ou faixa de telejornal), que o Claude preenche por variante. O kit de gráficos fica em
  `lib/thumbnail/draw_label.py` (`LabelLayer`, inclusive o VS do confronto). Cada variante traz um briefing de cena
  (`scene`: cenário, objeto, luz e cor) e, quando o vídeo mostra bem o objeto, o momento dele (`object_moment`):
  o `PickTakes` tira os quadros em volta, o Claude escolhe o melhor e diz se mostra mesmo a cena (`shows_subject`), e
  esse quadro (`analysis["subjects"]`) é o primeiro degrau do material. Sem ele, o `ResolveMaterial`
  (`services/acervo/`) junta candidatas: até 3 do acervo (busca em português) e até 8 por banco de mídia ativo, com a
  busca em inglês que o Claude escreveu (`bank_query`), horizontais primeiro. O `PickMaterial` manda as miniaturas
  numeradas ao Claude, que escolhe a que mostra mesmo a cena ou recusa todas (bancos devolvem uma mesa de som para
  "console portátil"). Só a escolhida é baixada inteira e entra no acervo, para a próxima thumb já achar. Sem nada
  aprovado, o `GenerateMaterial` gera a imagem pelo `image_prompt` que o Claude escreveu junto com o briefing (em
  inglês, sempre sem pessoas, texto nem logos), com um pintor (`shared/material_painters.py`): o `ApiPainter`, quando
  **Gerar imagens por API** está ligado na Central (confere o teto, grava o custo em `llm_calls` com o passo
  `image_api` e soma na thumb), ou o `LocalPainter` (Z-Image-Turbo), com **Gerar o material que faltar** ligado.
  Grava no acervo em `gerado/<busca>/<busca>-<modelo>-<semente>.png`, com o modelo e o prompt na descrição e a
  etiqueta "gerado por IA"; a próxima thumb com a mesma busca e o mesmo modelo já acha. Nos estilos com `object_cutout: true` (objeto herói), o Claude dá o nome
  do objeto em inglês (`object_en`) e o `CutOutObject` recorta com a ferramenta `segment`, gravando o PNG no acervo
  ao lado do original (`<nome>-recorte-<objeto>.png`) para não recortar de novo. Com a ferramenta fora do ar, a thumb
  usa a imagem inteira.
  O `RenderVariant` termina cada variante com um acabamento determinístico: a pessoa ganha contorno de luz e sombra
  (`PictureLayer.rim` e `shadow`), e um `FinishLayer` (contraste, saturação, nitidez e vinheta, pelo `finish:` do
  estilo: `vivid`, o padrão, `natural` ou `off`) entra por baixo do texto e dos gráficos, que ficam nítidos. Depois, o
  `CheckLegibility` (`lib/thumbnail/`) mede, sem custo: o tamanho da letra a 168 px de largura (o celular), o
  contraste do texto com o fundo, a área ocupada pelo texto, o tamanho da pessoa e o quanto o fundo é poluído. Os
  alertas aparecem no card de cada variante. Os limites (9 px, 3:1, 45%, 12% e as bordas) são inferidos: o 3:1 vem do
  contraste mínimo de texto grande do WCAG, e os outros são pontos de partida a ajustar com o uso.
  Com a ferramenta `imagegen` pronta e **Harmonizar as thumbs** ligado na Central, o `HarmonizeLayers` manda a
  montagem sem texto nem gráficos para o Qwen-Image-Edit (pedido em `content/thumbnails/harmonize.md`: unificar luz,
  cor e sombras sem mudar rostos nem posições), amplia o resultado com o Real-ESRGAN e desenha o texto e os gráficos
  por cima, nítidos. As pessoas recortadas também ganham upscale antes da montagem (`person_hd_key` na tomada, para não
  ampliar de novo). Na escolha dos quadros, o Claude também diz se o quadro tem uma pessoa de verdade
  (`has_person`); um close de objeto ou um rosto impresso numa nota não é recortado como pessoa.
  Com um **banco de rostos** no estilo do canal (uma pasta do acervo com fotos posadas, uma expressão por foto), até
  6 fotos entram como opções extras em cada grupo da escolha, com as fichas do acervo dizendo a expressão; o Claude
  usa uma quando ela combina mais com a variante que os quadros do vídeo (`face` na tomada).
- **Aprender com o teste A/B:** depois de testar as variantes no "Testar e comparar" do YouTube Studio, a página da
  thumb recebe a parte do tempo de exibição de cada uma (digitada: a API do YouTube não expõe o resultado). Cada
  resultado salvo põe na fila o `LearnFromAbTests`: o Claude compara vencedoras e perdedoras dos últimos 12 testes do
  canal, com as imagens, e escreve até 8 lições (com quantos testes apoiam cada uma) na identidade do canal. As
  lições entram no briefing de todas as próximas thumbs, ao lado das notas, e aparecem na página da identidade.
  Por fim, o juiz (`JudgeVariants`, etapa `judge`, prompt `content/thumbnails/judge.md`): o Claude vê cada variante
  no tamanho do celular (168 x 94) e grande, com os alertas das checagens, dá de 0 a 10 para legibilidade, ponto
  focal, contraste, emoção, curiosidade e honestidade da promessa, e recomenda a melhor. Uma variante com média abaixo
  de 7 e um pedido de correção passa uma vez pela mesma revisão do **Alterar com IA** (`ApplyRevision`), numa
  versão nova. Depois, o Claude compara cada variante corrigida com a de antes (`judge_compare.md`) e, quando a
  correção piorou (recorte quebrado, pessoa sumida, objeto errado), volta a original numa versão a mais. A nota, o
  comentário e a recomendação aparecem nos cards. Desliga na Central (**Juiz das thumbs**). As etapas de
  revisão ficam em `revisions`, fora da sequência, e usam o `RebuildVariant` para montar só uma variante numa versão
  nova: a `edit` (`EditVariant`) aplica o texto e os quadros escolhidos à mão; a `revise` (`ReviseVariant`) pede o
  novo plano ao Claude.
- **`app/worker/`:** reserva o próximo job (`FOR UPDATE SKIP LOCKED`), roda a etapa e decide a próxima:
  preparação → roteiro de cada rede → aprovação (ou direto, com `auto_approve` e nas revisões) → render → pronto. Um job com
  `study_id` é um estudo de mercado (`worker/run_study_job.py`), com as mesmas tentativas; um com `media_item_id`
  é a ficha de um arquivo do acervo (`worker/run_media_job.py`); os passos de canal (`worker/run_channel_job.py`) recortam a
  pessoa da thumb de referência (`cutout_reference`) e pesquisam o estilo sugerido (`suggest_thumbnail_style`); um com `thumbnail_id` é uma etapa de thumb
  (`worker/run_thumbnail_job.py`), que põe a seguinte na fila, com as mesmas tentativas. A cópia do S3 roda numa
  thread à parte (`worker/mirror_loop.py`), fora da fila de jobs, para uma cópia longa não segurar as gerações: a
  cada 30 s, confere se há rodada pedida ou vencida. Duas threads pegam jobs: a fila `main` (tudo que usa
  ferramenta) e a `research` (estudos, Crescimento e planos, que só falam com o Claude e podem esperar a Batch API);
  na subida, `ReleaseInterruptedJobs` devolve à fila o que ficou RUNNING. A fila `main` lembra a ferramenta de GPU
  do último job e prefere os jobs da mesma ferramenta (todas as transcrições, depois todos os recortes), para não
  trocar de modelo na placa a cada vídeo; um job criado há mais de 30 minutos passa na frente. As etapas declaram a
  ferramenta (`tool` na classe da etapa, `worker/gpu_steps.py` monta o mapa).

### Como criar um algoritmo

1. Criar `app/algorithms/<nome>/` com as etapas, o editor do roteiro, os parâmetros (se houver) e um `Algorithm` em
   `algorithm.py`, e o template `app/views/algorithms/<nome>/plan.html`.
2. Registrar em `app/algorithms/__init__.py`.
3. Colocar os prompts em `content/algorithms/<nome>/`.
4. Descrever o algoritmo na seção **Algoritmos** deste README.

### Como criar um algoritmo de thumb

1. Criar `app/algorithms/thumbnails/<nome>/` com um `ThumbnailLayout` e um `ThumbnailAlgorithm` em `algorithm.py`,
   montando as camadas com as peças de `shared/` (e criando lá as que outro algoritmo também vá usar). Para ter
   edição, uma etapa `edit` em `revisions`.
2. Registrar em `app/algorithms/thumbnails/__init__.py`.
3. Listar o algoritmo em `algorithms` nos estilos de `content/thumbnails/styles/` que ele entende.

### Como criar uma rede ou uma estratégia

- **Rede:** uma pasta `content/networks/<rede>/` com `network.md` e pelo menos uma estratégia.
- **Estratégia:** pela página **Estratégias** ou com um `.md` em `content/networks/<rede>/strategies/`. Ela aparece
  no formulário e no modo Auto.

### Testes

```bash
./studio test              # usa o .env; precisa do banco e do S3 rodando (entra na rede do compose)
./studio test tests/test_s3.py
```

Cada ferramenta de `tools/` tem os seus testes, que rodam numa imagem própria (`astroverso-studio-<capacidade>-test`), sem
GPU nem banco.

Os testes usam um banco separado (`<DATABASE_NAME>_test`), recriado a cada rodada. As configurações vêm das salvas
no banco principal, sempre com uma chave falsa da Anthropic: nenhum teste chama o Claude de verdade. Os testes do
WebDAV enviam arquivos de verdade para o WebDAV das Configurações (numa subpasta de teste) e são pulados quando ele
está sem endereço. Eles conferem,
entre outras coisas, que o `.env.example` lista todas as
variáveis usadas pelo app e pelo `compose.yaml`.
