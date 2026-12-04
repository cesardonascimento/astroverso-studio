from dataclasses import dataclass

from app.ai.image_api import IMAGE_APIS


@dataclass(frozen=True)
class Choice:
    value: str
    help: str = ""


MODEL_CHOICES = (
    Choice("claude-opus-5-5", "Mais cuidadoso, para planos e julgamentos difíceis. US$ 4 / 20 por milhão de tokens "
                              "(entrada / saída)."),
    Choice("claude-sonnet-5-5", "Metade do preço do Opus (US$ 2 / 10). Bom para cortes, estudos e o juiz das thumbs."),
    Choice("claude-haiku-5-5", "O mais barato (US$ 0,10 / 0,50). Para fichas e classificações simples."),
    Choice("claude-fable-5-2", "O mais capaz e o mais caro (US$ 8 / 40). Só se o Opus não der conta."),
)
EFFORT_CHOICES = (
    Choice("low", "Pensa pouco: rápido e barato. Para tarefas simples."),
    Choice("medium", "Equilíbrio entre custo e cuidado."),
    Choice("high", "Pensa mais antes de responder. Para planos e decisões."),
    Choice("xhigh", "Ainda mais raciocínio: mais lento e mais caro."),
    Choice("max", "O máximo de raciocínio. Só quando a qualidade pesa mais que o custo."),
)
MODELS = tuple(choice.value for choice in MODEL_CHOICES)
EFFORTS = tuple(choice.value for choice in EFFORT_CHOICES)


@dataclass(frozen=True)
class SettingField:
    key: str
    label: str
    kind: str = "text"
    secret: bool = False
    choices: tuple[Choice, ...] = ()
    hint: str = ""
    help: str = ""


@dataclass(frozen=True)
class SettingGroup:
    title: str
    hint: str
    fields: tuple[SettingField, ...]
    central: bool = False
    tool: str = ""


def model_field(key: str, label: str, help: str) -> SettingField:
    return SettingField(key, label, "select", choices=MODEL_CHOICES, help=help)


def effort_field(key: str, label: str) -> SettingField:
    return SettingField(key, label, "select", choices=EFFORT_CHOICES,
                        help="Quanto o Claude pensa antes de responder. Mais esforço custa mais tokens de saída.")


def searches_field(key: str, label: str) -> SettingField:
    return SettingField(key, label, "number", help="Máximo de buscas na web por chamada: US$ 10 por mil buscas, mais "
                                                   "os tokens das páginas lidas, que costumam ser o grosso do custo.")


CATALOG = (
    SettingGroup("Chaves e contas", "Chaves de APIs e acessos usados pelo studio.", (
        SettingField("anthropic_api_key", "Chave da API da Anthropic", secret=True),
        SettingField("elevenlabs_api_key", "Chave da API da ElevenLabs", secret=True,
                     hint="Opcional. Usada no teste de voz e, depois, na narração (Flash v2.5, US$ 0,05 por mil "
                          "caracteres, somado aos custos do mês)."),
        SettingField("elevenlabs_voice_id", "Voz da ElevenLabs",
                     hint="O ID da voz (Voice ID) na biblioteca da sua conta da ElevenLabs."),
        SettingField("gemini_api_key", "Chave da API do Gemini", secret=True,
                     hint="Opcional. Usada pelo Nano Banana na geração de imagens por API (crie no Google AI Studio; "
                          "o custo de cada imagem entra nos custos do mês)."),
        SettingField("youtube_api_key", "Chave da API do YouTube", secret=True,
                     hint="Opcional: vídeos em alta nos estudos."),
    )),
    SettingGroup("Cópia no WebDAV", "Cópia de segurança de uma via do S3 num Nextcloud (ou outro WebDAV), uma vez por dia.", (
        SettingField("webdav_url", "Endereço", hint="Vazio desliga a cópia."),
        SettingField("webdav_user", "Usuário"),
        SettingField("webdav_password", "Senha", secret=True),
        SettingField("webdav_mirror_dir", "Pasta da cópia",
                     hint="Recebe os arquivos do S3. O que sai do studio também sai de lá."),
    )),
    SettingGroup("Conteúdo", "Idioma dos textos gerados e país onde o criador mora.", (
        SettingField("content_language", "Idioma dos textos", hint="Código do idioma, como pt-BR."),
        SettingField("creator_country", "País do criador", "country"),
    )),
    SettingGroup("Acervo", "A pasta do material reutilizável nas criações, dentro do S3.", (
        SettingField("acervo_dir", "Pasta do acervo"),
    )),
    SettingGroup("Claude", "Modelo, esforço e buscas na web de cada tarefa. Os custos de cada chamada aparecem em Custos.", (
        model_field("cut_model", "Cortes (trechos e roteiro)", "Escolhe os trechos e escreve o roteiro de cada vídeo."),
        model_field("thumbnail_model", "Thumbs (análise, escolha e revisão)",
                    "Lê os quadros do vídeo, escolhe os melhores e revisa as variantes. Vê imagens."),
        SettingField("thumbnail_judge", "Juiz das thumbs", "select", choices=(
            Choice("on", "O Claude vê as variantes no tamanho do celular, dá notas e corrige uma vez as fracas."),
            Choice("off", "Sem juiz: as variantes saem como a composição montou."),
        ), help="Uma chamada a mais por thumb (com as imagens), mais uma por variante corrigida."),
        model_field("acervo_model", "Fichas do acervo", "Descreve cada item do acervo para as buscas."),
        model_field("study_model", "Estudos", "Pesquisa tendências, países, nichos e redes com busca na web."),
        effort_field("study_effort", "Esforço dos estudos"),
        searches_field("study_web_searches", "Buscas na web por estudo"),
        model_field("growth_model", "Planos de crescimento",
                    "Propõe caminhos e planos até a monetização: é onde a IA mais precisa pensar."),
        effort_field("growth_effort", "Esforço dos planos"),
        searches_field("growth_web_searches", "Buscas na web por plano"),
        SettingField("research_batch", "Batch API", "select", choices=(
            Choice("off", "Desligada: tudo na hora, pelo preço cheio."),
            Choice("studies", "Estudos e revisões de plano pela Batch: metade do preço dos tokens. Costuma levar menos "
                              "de 1 hora, mas pode levar até 24. As análises do Crescimento continuam na hora."),
            Choice("all", "Toda pesquisa pela Batch, incluindo as análises e os planos novos do Crescimento: o "
                          "máximo de economia, com espera em tudo."),
        ), help="A Batch API processa os pedidos sem pressa pela metade do preço dos tokens (as buscas na web "
                "custam o mesmo). Os jobs da Batch rodam numa fila própria, sem travar a GPU."),
    ), central=True),
    SettingGroup("Fila de criação", "Os pedidos novos entram na fila de criação sem gastar nada e esperam a janela "
                                    "automática, o botão Processar agora ou o Urgente. Sem horário fixo: o studio "
                                    "confere a janela ao ligar e a cada rodada do worker; desligado na janela, os "
                                    "pedidos esperam a próxima.", (
        SettingField("creation_window", "Janela automática", "select", choices=(
            Choice("on", "Processa a fila sozinho dentro da janela, com o PC ocioso (à noite, por exemplo)."),
            Choice("off", "Só processa quando você clicar em Processar agora ou Urgente."),
        ), help="Quando a fila de criação começa sozinha."),
        SettingField("creation_window_start", "Começa às (hora)", "hour",
                     help="Hora local em que a janela abre. Se for maior que o fim, a janela atravessa a meia-noite."),
        SettingField("creation_window_end", "Termina às (hora)", "hour",
                     help="Hora local em que a janela fecha. Um job já começado termina mesmo depois dela."),
    ), central=True),
    SettingGroup("Teto mensal", "Limite das despesas do mês com o Claude e as APIs pagas. A 80% o valor no menu do "
                                "usuário e no Dashboard fica amarelo; a 100% as chamadas pagas param e os jobs esperam na fila (tentam de "
                                "novo a cada 30 minutos) até você subir o teto ou o mês virar. O resto (download, "
                                "transcrição, render) continua.", (
        SettingField("monthly_budget_usd", "Teto do mês (US$)", "money",
                     help="0 desliga o teto. O estudo de custos estima uns US$ 13 a 14 por mês com 3 contas e um "
                          "vídeo por dia em cada uma; o recomendado deixa folga para estudos e testes."),
    ), central=True),
    SettingGroup("Transcrição", "Whisper na GPU, com o tempo de cada palavra. No Auto, a ferramenta escolhe o modelo e "
                                "a precisão pela VRAM livre. Para fixar, use WHISPER_MODEL e WHISPER_COMPUTE_TYPE no "
                                ".env e rode ./studio restart.", (), central=True, tool="transcribe"),
    SettingGroup("Recorte de pessoas", "Tira o fundo dos quadros das thumbs. No Auto, escolhe o modelo e o dispositivo "
                                       "pela VRAM e pela RAM. Para fixar, use CUTOUT_MODEL e CUTOUT_DEVICE no .env e "
                                       "rode ./studio restart.", (), central=True, tool="cutout"),
    SettingGroup("Imagem (edição e geração)", "Qwen-Image-Edit-2509 e Z-Image-Turbo (Nunchaku, 4 bits) e "
                                              "Real-ESRGAN, na GPU. Sem uma placa NVIDIA com 11 GB ou mais, fica "
                                              "desligada e as thumbs saem só com o acabamento determinístico.", (
        SettingField("thumbnail_harmonize", "Harmonizar as thumbs", "select", choices=(
            Choice("on", "A IA unifica luz, cor e sombras da montagem (sem o texto, que entra depois, nítido) e as "
                         "pessoas recortadas ganham upscale. Cerca de 30 s por variante na GPU."),
            Choice("off", "A montagem sai como foi composta, só com o acabamento determinístico."),
        ), help="Usa a ferramenta imagegen. Sem custo de API; ocupa a GPU."),
        SettingField("thumbnail_generate", "Gerar o material que faltar", "select", choices=(
            Choice("on", "Sem imagem no acervo nem nos bancos, o Z-Image-Turbo gera o cenário ou o objeto pelo "
                         "briefing de cena (cerca de 15 s) e grava no acervo, em gerado/, com o selo de IA."),
            Choice("off", "Sem imagem achada, a thumb usa um quadro do próprio vídeo."),
        ), help="Nunca gera pessoas: a pessoa vem sempre do vídeo."),
    ), central=True, tool="imagegen"),
    SettingGroup("Imagem por API", "Geração de imagens por um modelo pago na nuvem, para o material das thumbs que o "
                                   "vídeo, o acervo e os bancos não têm. Cada imagem entra nos custos do mês e no teto.",
                 (
        SettingField("image_api", "Gerar imagens por API", "select", choices=(
            Choice("off", "Desligado: o material que faltar vem do Z-Image-Turbo local (se ligado acima) ou de um "
                          "quadro do vídeo."),
            *(Choice(key, f"{option.label}: gera o material que faltar no lugar do modelo local.")
              for key, option in IMAGE_APIS.items()),
        ), help="Precisa da chave da API correspondente em Chaves e contas."),
        SettingField("image_api_model", "Modelo da API de imagem", "select", choices=tuple(
            Choice(model, label) for option in IMAGE_APIS.values() for model, label in option.models.items()),
            help="Preços oficiais por imagem; a thumb usa imagens 2K."),
    ), central=True),
    SettingGroup("Vídeo (render)", "FFmpeg da ferramenta video: monta os cortes, queima as legendas e confere a "
                                   "qualidade.", (
        SettingField("render_encoder", "Codificador do render", "select", choices=(
            Choice("h264_nvenc", "NVENC na GPU: rápido e libera a CPU. Gasta uns 15 a 25% mais bits que o x264 para a "
                                 "mesma qualidade, o que não pesa no upload (as redes recodificam). Sem NVENC na "
                                 "máquina, o render usa o libx264."),
            Choice("libx264", "x264 na CPU: arquivo um pouco menor, mas ocupa todos os núcleos durante o render."),
        ), help="Quem comprime o vídeo final. Os dois geram H.264 em yuv420p, o que as redes pedem."),
    ), central=True, tool="video"),
    SettingGroup("Download", "yt-dlp da ferramenta download, atualizado a cada ./studio update.", (),
                 central=True, tool="download"),
)


def catalog_fields() -> list[SettingField]:
    return [field for group in CATALOG for field in group.fields]
