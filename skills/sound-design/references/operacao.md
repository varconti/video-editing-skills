# Operação local dos efeitos

## Acervo e pesquisa

Se o projeto precisar de um som ou uma faixa que falte no material disponível, use a [biblioteca CC0 do OpenFilm](https://github.com/openfilm/library) como fonte complementar. Consulte apenas termos públicos. Confira a origem, o arquivo e o item do catálogo antes de usar. Registre o link e a licença no projeto. Mantenha as aquisições separadas do acervo original e das combinações aprovadas.

Use Python 3.11 ou superior com NumPy, FFmpeg e ffprobe disponíveis. Não há mídia incluída. Execute na pasta de trabalho, trocando `scripts/sfx.py` pelo caminho do script. Aponte `--root` para o acervo autorizado ou defina a variável de ambiente `SFX_ROOT`. O índice SQLite e o histórico ficam em `.sound-design` no diretório de trabalho. Para mudar a pasta, passe `--store` antes do subcomando ou defina `SFX_STORE`. Mantenha o índice, os planos e os relatórios fora de repositórios públicos, pois contêm caminhos de mídia. Use um índice separado por acervo.

```sh
python3 -B scripts/sfx.py stats
python3 -B scripts/sfx.py --root ./efeitos search "impacto grave curto sem glitch" --max-duration 2 --limit 4
python3 -B scripts/sfx.py --root ./efeitos search "a expectativa cresce até o anúncio"
python3 -B scripts/sfx.py --root ./efeitos index
```

- `stats` lê o último índice concluído. `search` e `plan` verificam as alterações a cada uso. O [indexador](../scripts/index_sfx.py) consulta os CSVs, mede arquivos novos ou modificados e retira do catálogo os que saíram da raiz. Uma pasta vazia ou unidade ausente conserva o índice. Não há processo residente. Se interrompido, retome com `index`. Para nova medição integral, `index --force`. Para uma raiz diferente use `--root` e `--store` separados antes do subcomando. Nunca escreva na biblioteca de origem.
- Duração, canais e frequência de amostragem vêm do áudio decodificado. `attack` é o início aproximado do primeiro bloco de 64 amostras que alcança −24 dB em relação ao pico. `peak_time` é o instante do maior pico amostral. Ambos em segundos. `peak_db` e `rms_db` são dBFS. `dominant_hz`, `centroid`, `bass` e `treble` medem a frequência de maior energia, centroide e frações da energia abaixo de 250 Hz e a partir de 4 kHz. Confira transientes delicados, caudas e mudanças de intensidade ouvindo o som.
- A [busca](../scripts/rank_sfx.py) combina nomes, descrições, sinônimos PT/EN e características acústicas. O [interpretador local](../scripts/sense.py) usa [NaturalLanguage](../scripts/sense.swift) opcional do macOS para aproximar frases indiretas de 12 intenções em português ou inglês. São vetores de texto. Em outros sistemas, ou sem modelo ou confiança, permanece a seleção por vocabulário e acústica. Consulte `reasons`. `--exclude ID` bloqueia também cópias idênticas. Os previews, vídeos sem áudio, erros e arquivos silenciosos ficam fora da seleção. A presença no catálogo não demonstra autorização comercial.

## Plano de eventos

Use arquivo de trabalho em JSON com nova saída por versão. A voz e a música opcionais devem apontar para stems separados, alinhados ao zero da sequência e com duração suficiente. Respeite curvas e cortes aprovados. O [planejador](../scripts/sfx_events.py) aceita a estrutura abaixo.

```json
{
  "fps": "30000/1001",
  "frames": 150,
  "events": [
    {"id":"press","frame":24,"kind":"silence"},
    {"id":"scroll","frame":45,"kind":"texture","priority":"secondary"},
    {"id":"result","kind":"confirm","frame":75,"confirmedAt":75,"basis":"a lista passou a exibir o novo item","query":"notificação discreta","level_db":-26},
    {"id":"end","frame":125,"kind":"silence"}
  ]
}
```

Neste exemplo o botão já responde visualmente. A rolagem fica sem reforço e só a chegada de um item fora do foco recebe um aviso. Se a imagem também resolver a chegada, omita o aviso. Um plano com zero efeitos é válido. Se não há SFX a acrescentar, mantenha as pistas originais, sem passar uma mix pronta por nova atenuação.

- Em vez de repetir tempos, use `film` com caminho absoluto do mapa de [film.py](../../video-production-workflow/scripts/film.py) ou o próprio objeto. No evento, use `cue` com o ID em vez de `frame`. Em um mapa com `scenes[].cues[].sfx`, omita `events` para seguir as marcações sonoras. O mapa recalcula posições locais. Marque qualquer sucesso com `kind: confirm`, `confirmedAt` e `basis` na própria fonte. Se usar `motion` com um cue, o pico medido precisa cair na janela global dele.
- Tipos disponíveis em `kind` incluem `click`, `typing`, `confirm`, `whoosh`, `impact`, `anticipation`, `ambience`, `texture`, `custom` e `silence`. Em `sfx.py plan`, uma trajetória sem `kind`, `query` ou `asset_id` no evento ou na camada é registrada em `skipped` como `motion_only`. Para reproduzir um mapa antigo que dependia de um whoosh implícito, declare `kind: whoosh` nesse gesto. O comando `mix` continua reproduzindo os planos salvos. Em integrações Python novas, chame `build_plan(..., explicit_motion=True)` para seguir a CLI. Chamadas antigas sem esse parâmetro preservam o comportamento anterior. Use `motion` em whoosh com pontos consecutivos [quadro, x, y] globais ou o resultado de [spacing.py](../../video-production-workflow/scripts/spacing.py). A maior velocidade determina a âncora. Movimentos estacionários e gestos secundários sem `enabled:true` ficam sem evento sonoro. `silence` omite uma ação, sem apagar a trilha ou as caudas já em curso.
- Se uma passagem de ar for intencional, um evento possível é `{"id":"air","kind":"whoosh","motion":[[29,0,0],[30,4,0],[31,16,0],[32,18,0]]}`. Para testar uma segunda camada, use `layers` no evento escolhido e compare com a primeira isolada. Um fechamento mecânico poderia usar `[{"query":"trava metálica curta","level_db":-24},{"query":"corpo grave seco","level_db":-32,"offset_ms":32,"trim_ms":100}]`.
- Use `query` ou fixe `asset_id` após escuta. `anchor` admite `attack`, `peak`, `start` ou `end`. `offset_ms` negativo antecipa. A confirmação exige prova e nunca aceita antecipação. `trim_ms` limita a duração após o ataque ou início. Para cliques, o padrão de 180 ms evita o som tardio de soltar o mouse. Use `null` para o take completo. `pan` de −1 a 1 controla o balanço. `level_db` é o alvo de pico da camada antes da atenuação. `max_duration` filtra o arquivo completo em segundos. O campo `exclude` na raiz bloqueia IDs. O `cooldown` padrão impede repetir uma das quatro últimas seleções automáticas. Um ID fixo permite uma repetição intencional.

```sh
python3 -B scripts/sfx.py --root ./efeitos plan eventos.json --client exemplo --out plano-v01.json
python3 -B scripts/sfx.py mix plano-v01.json --out audicao-v01 --trial
```

## Mixagem e montagem

A [mixagem](../scripts/mix_sfx.py) valida o SHA-256 dos efeitos e cria WAV estéreo PCM 24 bits a 48 kHz. Sob voz ativa, reduz até 7 dB de efeitos e 8 dB de música. Música ativa reduz os efeitos em até mais 2 dB. O detector mede energia de pistas separadas. Não faça ducking duplicado sobre uma mix pronta. O teto geral é −3 dBFS amostral. Faça conferência de loudness e true peak na entrega.

O arquivo `report.json` inclui `anchor_sample`, `start_sample`, `insert_sample` e `end_sample` exclusivo. Na montagem, coloque cada WAV de `layers` em `insert_sample` ou use `--pad-layers` e alinhe no zero. A saída já incorpora os ganhos e recortes. Conserve o plano e os originais para revisões. Use as camadas ou o barramento `sfx.wav`. Somar os dois duplica os efeitos. Mantenha `review.wav` fora da soma. A memória de trabalho cresce com o comprimento das pistas. Para programas longos trabalhe por trecho, mantendo um mapa das posições de origem.

Quando houver remontagem por evento, confira se as caudas cabem nas pistas e se a soma dos clipes reproduz o stem de efeitos. Compare voz, música e efeitos somados com o pré-master no mesmo ponto da cadeia de ganho, antes da limitação final. Use o mesmo início, canais e taxa de amostragem. Se houver processamento no barramento, reproduza-o na comparação. Nas pausas planejadas de efeitos, confira o stem isolado e depois a continuidade da voz e da música na mix.

## Histórico e aprovação

`--client` identifica a conta com um nome estável em minúsculas. Após `mix` com cliente, as 40 últimas escolhas vão para o histórico local de uso. `--trial` evita essa gravação. O histórico não cria favoritos. Consulte a biblioteca da conta na raiz privada já usada pela produção.

```sh
python3 -B scripts/sfx.py recall --client exemplo --client-root "./producao/exemplo"
```

Somente para uma combinação com aprovação explícita, siga a [regra da biblioteca da conta](../../video-production-workflow/references/biblioteca.md). Registre com `client_motion.py add`, usando `--kind som`, `--source` com o plano JSON editável relativo à raiz, `--part` igual ao ID exato do evento, uso, limites, data, fonte curta e `--confirmed`. O registro preserva versões, sem copiar mídia. O aceite do filme inteiro não aprova automaticamente cada combinação.

Em `recall`, `search` ou `plan`, acrescente `--client exemplo --client-root "./producao/exemplo" --approved ID VERSAO` e informe a biblioteca por `--root` antes do subcomando para verificar a origem e os efeitos e dar preferência aos takes autorizados. Após conferir o contexto atual, use `"reuse":"ID_DO_EVENTO_ANTERIOR"` no evento novo para recuperar exatamente as camadas, volumes, balanço e deslocamentos desse evento. Forneça o novo sincronismo e uma nova evidência quando envolver confirmação. Nenhum evento vizinho recebe aprovação implícita.
