---
name: sound-design
description: Escolher e comparar trilhas com a locução, analisar BPM, compassos e cortes musicais no animatic. Selecionar, sincronizar e mixar SFX para vídeo. Usar para sound design, foley, cliques, digitação, ambiente, transições, efeitos em camadas, acervos locais e combinações sonoras aprovadas por cliente, em português ou inglês.
---

# Sound design para vídeo

Use a etapa pedida. Busca e avaliação ficam em leitura do acervo. Para um trabalho novo, consulte a [produção de vídeo](../video-production-workflow/SKILL.md) se instalada e recupere o briefing, a versão da montagem, as restrições e a identidade sonora da conta. Se o pedido for só análise, silêncio, sem exportar ou revisão na timeline, preserve esse limite. O agente prepara os dados e executa as buscas.

## Trilha e animatic

Se a escolha estiver aberta, [compare as trilhas na cena](references/musica.md) com a mesma voz e volume percebido equivalente. Quando a trilha orientar a montagem, use o mapa musical desse guia com `scripts/sfx.py music`. Use batidas, compassos e mudanças de energia para escolher onde a cena ganha com um acento. Deixe espaço entre os acentos. Revise a distância entre cortes e música após a montagem. Sincronize automaticamente apenas grafismos livres em janelas definidas. Mantenha voz, cliques reais, confirmações e durações fechadas.

## Decidir o que precisa ser ouvido

Ouça o trecho em contexto, com a voz, o ambiente, a música e os sons já presentes. Decida primeiro se falta algo. Uma respiração pode sustentar uma pausa e o som direto pode dar presença ao gesto. Mesmo a ação principal pode ficar sem SFX. Quando a cena já funciona, preserve a mix. Se o pedido for experimentar, teste em uma versão separada. Deixar um gesto sem efeito mantém o som original e as caudas em curso.

- Avalie a hierarquia e a antecipação dos acentos conforme a intenção do filme. Evite pontuar automaticamente cada corte, batida ou movimento. Para um gesto físico, teste primeiro um som natural compatível com a fonte e a distância. Para uma proposta estilizada, siga a energia da marca e do briefing.
- Nos efeitos escolhidos, alinhe o ataque ao contato, o pico de ar à velocidade e a cauda ao repouso. Antecipe o ambiente seguinte se isso ajudar a passagem. Em 3D, ouça separadamente o objeto em movimento e o material que recebe o impacto. Por exemplo, o papel pode flexionar e recuar enquanto o metal ressoa no contato. Use só as camadas que tornam a ação mais clara.
- Em listas narradas, decida o ritmo sonoro do conjunto à parte dos destaques visuais. Experimente marcar a abertura ou a conclusão e deixar as palavras intermediárias livres. Numa troca de apresentador, ouça se a batida já faz a passagem.
- Numa interface, diferencie pressionar, processar e confirmar. Deixe a resposta nativa conduzir quando for suficiente. Nunca anuncie sucesso pelo clique. Confira o quadro do estado real. Se a marca pedir cartão estático ou ausência de whooshes, respeite essa direção. Para teclas, escolha gravações compatíveis com o dispositivo e varie os takes.
- Na revisão, mantenha o mesmo corte em reprodução e compare com e sem cada acréscimo, em volume percebido equivalente, inclusive em volume baixo. Se o efeito repetir a imagem, disputar com a fala ou tornar a ação artificial, teste removê-lo antes de baixar o ganho. Se a cena perder intenção sem ele, ajuste timbre, ataque, nível ou cauda. Preserve a direção já aprovada.

## Executar

O [guia técnico](references/operacao.md) detalha o formato de eventos, o reaproveitamento e as saídas. Resolva os caminhos dos scripts a partir desta pasta. A entrada é [sfx.py](scripts/sfx.py). Use Python 3.11 ou mais recente com NumPy e FFmpeg/ffprobe no PATH. Trabalhe fora do acervo e da pasta da skill. Nos exemplos, substitua `scripts/sfx.py` pelo caminho do script. A busca, a indexação e o planejamento exigem uma pasta de efeitos autorizados (`--root` ou `SFX_ROOT`). O mapa musical funciona sem acervo. Para cruzar o mapa com cenas, medir trajetórias ou consultar aprovações, instale também `video-production-workflow` na mesma pasta de skills.

1. **Selecionar.** Para os gestos escolhidos, busque com `python3 -B scripts/sfx.py --root ./efeitos search "tecla curta e discreta" --limit 3`. A busca e o planejamento atualizam o índice incrementalmente. Ouça os candidatos relevantes. Considere origem, uso permitido, densidade, timbre, ataque e cauda. Os termos comerciais dos pacotes precisam ser conferidos quando houver dúvida sobre o uso.
2. **Reaproveitar.** Em cliente recorrente, consulte a [biblioteca da conta](../video-production-workflow/references/biblioteca.md) pelo comando `recall`. Confirme limites, aprovação específica e se ainda cabe na peça. O histórico de uso só controla repetição. Propostas não são aprovações.
3. **Sincronizar.** No mapa de cenas, deixe os eventos puramente visuais sem `sfx`. Para marcar uma decisão de silêncio, use `kind: silence`. Gere `plan` só quando houver sons a preparar. Uma trajetória em `motion` sozinha fica em `skipped`. Escolha `kind: whoosh` apenas se a passagem de ar fizer sentido. Confira as omissões e atualize o plano após mudanças no corte. Os tempos são locais à sequência, com o primeiro quadro em zero.
4. **Ouvir e entregar.** Para audições, rode `mix --trial` em nova pasta de trabalho. Assim o teste fica fora do histórico de uso. Compare camada, conjunto e cena com a imagem. Use a skill do editor para colocar as pistas editáveis quando uma montagem for solicitada e confira as posições por leitura independente. Preserve o projeto-base e suas escolhas de volume, música, fades e processamento. Valide o resultado final no destino.
