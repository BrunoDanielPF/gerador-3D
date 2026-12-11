# E00 — Onde a qualidade se perde entre mestre, LOD e pintura

**Rodada concluída em 11/12/2026**, nos quatro controles: pescador, gato, capivara e baú. Foram comparados o mestre denso, os três LODs existentes e dois controles adicionais de redução sem reconstrução das rodas. Nenhum modelo principal, textura ou configuração de geração foi alterado.

O resultado separa três constatações: **já existe desacordo com as referências no mestre; reduzir para aproximadamente 8 mil triângulos quase não muda o contorno global; o relevo e a pintura precisam de medidas próprias**. Isso não permite atribuir uma porcentagem causal da qualidade a cada etapa nem confirma a correção da duplicação facial.

## Comparações reais

Cada linha usa a mesma câmera nas quatro colunas: referência, mestre cinza, LOD 0 cinza e LOD 0 com cor sem iluminação adicional. A imagem pintada é o controle existente, não uma nova geração ou uma correção aprovada.

![Quatro modelos: referência, mestre, LOD e pintura](images/stage-quality/all-models.webp)

O pescador continua como exemplo principal:

![Pescador em três ângulos: mestre, LOD e pintura](images/stage-quality/fisher-overview.webp)

## Método e controles

- Oito vistas a 512 × 512 por caso, com câmeras iguais entre as etapas no protocolo fixo. As cardinais vêm dos metadados; as oblíquas ausentes são ajustadas uma vez sobre o LOD 0 existente, antes das medições. Esse enquadramento pode favorecer o controle; não é câmera física conhecida.
- Um segundo protocolo estima **uma única translação/escala 3D compartilhada** por etapa, equivalente a reenquadrar as câmeras em conjunto. Usa somente as quatro cardinais, proxies com limite de 8 mil triângulos, até 600 avaliações, translação limitada a 4% da extensão e escala 0,94–1,06. Não ajusta rotação, FOV ou cada vista independentemente.
- Os quatro três quartos ficam fora desse reenquadramento. A reserva não é de toda a pipeline: as referências são casos conhecidos de desenvolvimento e duas oblíquas da capivara já condicionam a pintura local salva. Não há teste cego de generalização nesta rodada.
- Gato e capivara usam um caminho estrutural que reconstrói rodas. Por isso, mestre → LOD não equivale somente à decimação. Foi gerado um controle adicional com o mesmo orçamento de triângulos e redução fechada, sem reconstruir rodas; não é uma reprodução bit a bit do caminho estrutural.
- Todas as entradas e arquivos de origem foram conferidos por SHA256 antes/depois. Os relatórios registram código executado por hash, versão-base `44728cc`, parâmetros, dependências, fontes e cobertura. A implementação nova ainda estava em trabalho quando foi executada; os hashes dos fontes identificam seu conteúdo exato.

São **18 etapas geométricas**, **288 avaliações de silhueta** nos dois protocolos e **192 pares cinza/cor** com a mesma geometria/câmera. Todos os ajustes do reenquadramento final concluíram dentro do orçamento. A rodada completa final levou cerca de **105 s**, sem nova inferência neural.

## 1. Forma: desacordo anterior à redução

Média do erro simétrico entre contornos nas oito vistas, em pixels. Menor é melhor. É uma medida da silhueta completa, não dos olhos, detalhes internos ou profundidade real.

| Caso | Mestre denso | LOD 0 (~8 mil) | LOD 1 (~4 mil) | LOD 2 (~2 mil) |
| --- | ---: | ---: | ---: | ---: |
| Pescador | 3,833 | 3,834 | 3,850 | 3,866 |
| Gato | 4,028 | 4,028 | 4,066 | 4,227 |
| Capivara | 4,399 | 4,214 | 4,235 | 4,380 |
| Baú | 3,302 | 3,299 | 3,305 | 3,308 |

As IoUs mestre → LOD 0 foram: pescador **0,85353 → 0,85326**, gato **0,91490 → 0,91420**, capivara **0,92249 → 0,92496** e baú **0,92324 → 0,92325**. Pescador e baú preservam quase integralmente o contorno global, embora possam perder detalhe interno. A capivara melhora esse contorno no caminho estrutural; isso não comprova que todas as peças ou proporções ficaram corretas.

Não faz sentido atribuir todo o defeito atual ao orçamento low poly: parte do desacordo com os desenhos já está na reconstrução/enquadramento do mestre. Tampouco esses números identificam, sozinhos, se a causa é o motor, a câmera, a identidade de uma peça ou a inconsistência entre desenhos.

![Pescador: mestre e três LODs cinza](images/stage-quality/fisher-lods.webp)

### Separação do caminho estrutural

| Caso | Distância visível média: redução sem rodas → mestre | LOD 0 estrutural → mestre | Contorno da redução sem rodas / LOD 0 |
| --- | ---: | ---: | ---: |
| Gato | 2,46 mm | 9,09 mm | 4,050 / 4,028 px |
| Capivara | 2,68 mm | 5,38 mm | 4,391 / 4,214 px |

As distâncias comparam os pontos visíveis na mesma posição de tela, em sobreposição interior, **na escala virtual de 2 m dos assets**. Não são medidas físicas do objeto ilustrado, nem distância de Hausdorff de toda a superfície. A diferença do caminho estrutural inclui simplificação e reconstrução de peças; não pode ser chamada de perda causada apenas pela redução. Uma distância maior ao mestre também pode representar uma correção intencional.

![Gato: mestre, redução sem rodas e caminho estrutural](images/stage-quality/cat-structural-ablation.webp)

![Capivara: mestre, redução sem rodas e caminho estrutural](images/stage-quality/capy-structural-ablation.webp)

### Reenquadramento compartilhado: ganho não garantido

Erro nas quatro oblíquas excluídas do reenquadramento, para o LOD 0:

| Caso | Câmeras fixas | Após reenquadramento compartilhado |
| --- | ---: | ---: |
| Pescador | 5,341 px | 5,337 px |
| Gato | 4,592 px | 4,638 px |
| Capivara | 4,873 px | 4,882 px |
| Baú | 3,675 px | 4,004 px |

Esse ajuste global restrito não resolveu as divergências reservadas; nenhum reenquadramento foi promovido. No mestre do baú, o erro reservado subiu de 3,681 para 4,812 px apesar da melhora do objetivo de treinamento. Portanto, melhorar as vistas usadas no ajuste não basta.

O [ensaio anterior de contornos](CONTORNOS-ENTRE-MODELOS.md) usava envelopes convexos e outra combinação de treinamento/objetivo. Seus ganhos não são equivalentes aos da malha rasterizada com quatro cardinais usados aqui. Isso reforça a necessidade de conferir superfícies e observações internas, além do envelope.

## 2. Relevo: existe perda, e os mapas de normais ajudam

Comparação da imagem cinza do LOD 0 com a do mestre, sob a mesma iluminação. O erro de sombreamento abaixo é RGB normalizado do material cinza; não é fidelidade à pintura da referência.

| Caso | LOD 0: erro sem mapa de normais | Com mapa de normais | Redução desse erro |
| --- | ---: | ---: | ---: |
| Pescador | 0,02214 | 0,00194 | 91,3% |
| Gato | 0,02779 | Não disponível no controle | Não disponível |
| Capivara | 0,03582 | 0,01296 | 63,8% |
| Baú | 0,00967 | 0,00077 | 92,0% |

Os mapas recuperam boa parte da aparência do relevo do mestre. Não recuperam volume, silhueta ou profundidade que não existam na malha reduzida. Na capivara, o caminho estrutural também muda a superfície em relação ao mestre; isso limita a interpretação de sua diferença global de sombreamento.

![Pescador: mestre, geometria reduzida e relevo por normais](images/stage-quality/fisher-relief.webp)

Na região da cabeça, o erro de sombreamento do pescador cai de **0,02058 para 0,00144**, e o da capivara de **0,01326 para 0,00110**. As médias têm oito vistas válidas para pescador e seis para capivara, usando máscaras SAM anteriores. A cabeça do gato ficou **não disponível** por identidade ambígua; o baú é controle sem rosto. Não foram inventadas métricas faciais para preencher essas lacunas.

![Pescador: comparação recortada da cabeça](images/stage-quality/fisher-head-detail.webp)

## 3. Pintura: aparência residual e perda entre LODs

Não existe um mestre colorido equivalente nesses controles. Por isso, **não foi comparado RGB cinza com RGB pintado**, nem calculada uma suposta porcentagem de perda de pintura em relação ao mestre.

O que foi medido é o erro da cor renderizada sem luz adicional em relação à referência. Dentro de cada caso, todos os LODs usam os mesmos pixels: interior comum das máscaras, com margem de dois pixels, e pontos visíveis que permanecem próximos entre LODs (tolerância de 0,5% da extensão do mestre). Isso reduz efeitos de borda/oclusão, sem remover todas as diferenças de forma ou câmera.

| Caso | RGB LOD 0 | RGB LOD 1 | RGB LOD 2 | Mudança LOD 2 / LOD 0 | Cobertura média da referência |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pescador | 0,06255 | 0,06333 | 0,06511 | +4,1% de erro | 82,3% |
| Gato | 0,11543 | 0,11745 | 0,12496 | +8,3% de erro | 52,3% |
| Capivara | 0,09888 | 0,10035 | 0,10548 | +6,7% de erro | 68,8% |
| Baú | 0,05045 | 0,05064 | 0,05152 | +2,1% de erro | 92,2% |

A cobertura é diferente entre objetos, portanto os números não formam um ranking geral de qualidade entre personagens. A região fora da cobertura continua sem avaliação fotométrica pareada; especialmente no gato, ela é relevante.

Nos quatro três quartos, o erro do LOD 0 foi **0,10206 / 0,20777 / 0,17487 / 0,09528**, respectivamente. Ele é maior que a média das oito vistas em todos os casos. Isso identifica maior desacordo de aparência nessas vistas; não separa perfeitamente pintura de geometria/câmera. As referências de pintura salvas são quatro no pescador, gato e baú, e seis na capivara, incluindo dois recortes oblíquos da cabeça.

Em alguns casos, o RGB médio das oblíquas diminui no LOD menor, mesmo com piora da geometria ou da média geral. Borrar/perder um detalhe pode reduzir um erro RGB. **RGB isolado não aprova nitidez, estampas, identidade de olhos nem ausência de duplicação.** A inspeção dos renders e futuras correspondências regionais continuam necessárias.

Nos **192 pares** cinza/cor, a máscara renderizada foi exatamente igual sob a mesma câmera: zero pixels de silhueta alterados pela pintura. Uma marca pintada pode parecer uma peça duplicada sem alterar o contorno externo; essa igualdade não prova que a geometria interna esteja correta.

## Topologia: achado adicional nos LODs do gato

A conferência por coordenadas exatas identificou **7 arestas não manifold no LOD 1 e 8 no LOD 2 do gato**, com até quatro faces incidentes na mesma aresta. Não foram encontradas arestas de borda aberta nesses dois arquivos: o resultado é compatível com contatos coincidentes entre superfícies, e não permite afirmar que haja um buraco visível. O mestre e o LOD 0 do gato passaram; as demais etapas medidas também passaram no critério de fechamento após solda exata.

Os arquivos originais foram preservados e esse achado não invalida os renders, mas impede declarar todos os LODs conformes nesse critério. A correção/validação do caminho estrutural e da exportação desses níveis entra como pendência de E05 antes de uma promoção de qualidade. Não foi feita uma reparação silenciosa para melhorar a auditoria.

## 4. Decisões para o próximo ciclo

| Evidência | Decisão |
| --- | --- |
| Erro de contorno já presente no mestre, com pouca perda adicional no LOD 0 | Manter E01: comparar motores no mestre e separar enquadramento de forma, sem apostar apenas em mais polígonos |
| Reenquadramento global não melhora as vistas reservadas consistentemente | Priorizar E02/E04 com identidade de peças e pontos internos confirmados; não promover o ajuste global |
| Mapas de normais aproximam o sombreamento do mestre | Preservar esse recurso; tratar relevo e volume como coisas diferentes |
| Aparência pior nas oblíquas e maior erro médio nos LODs menores | Preparar E03: aparência coerente no mestre e transferência controlada aos LODs, com proteção das estampas |
| Cabeça do gato não identificada com confiança | Manter abstenção e melhorar identidade antes de correção facial; não ajustar parâmetros para fazer só a capivara passar |

**E00 está concluída como diagnóstico.** E01–E05 permanecem planejadas; nenhuma mudança de motor, correção facial, pintura do mestre ou animação é declarada implementada por este relatório. O problema de duplicação continua pendente.

## Reprodução, integridade e testes

```powershell
./.venv/Scripts/python.exe scripts/benchmark_stage_quality.py --output data/experiments/NOVA-AUDITORIA
./.venv/Scripts/python.exe scripts/report_stage_quality.py data/experiments/NOVA-AUDITORIA
./.venv/Scripts/python.exe -m pytest tests/test_stage_quality.py -q
```

Os comandos exigem os quatro controles locais. O primeiro cria uma pasta nova e manifesto antes de executar; o segundo só publica relatórios completos dos quatro casos, com entradas e código iguais aos hashes registrados. Os GLBs completos e passagens brutas continuam fora do Git. Publicados: [JSON compactado](experimentos/stage-quality-2026-12-11.json), [CSV](experimentos/stage-quality-2026-12-11.csv) e [procedência das imagens](images/stage-quality/sources.json).

A execução usa um renderizador/contexto por vez. Uma tentativa intermediária falhou com `wglMakeCurrent` ao abrir vários contextos no Windows; foi corrigida a sequência do **auditor**, sem mudar o renderizador de produção. A rodada final `stage-quality-v4` terminou completa, com hashes dos controles preservados. O processo teve cerca de 1.528 MiB de RAM na maior amostra registrada; isso não é pico de VRAM. Não houve medição nova de pico GPU.

Validação: **246 testes Python e 30 JavaScript passaram**, além de sintaxe e integridade dos artefatos. Os 18 testes novos cobrem perdas locais, máscaras comuns, unidades de distância/normais, evidência ausente, exclusão das vistas reservadas do reenquadramento e recusa de publicar dados incompletos ou com fontes/código alterados. As 16 imagens curadas incluem comparações por modelo, LODs, relevo, cabeça onde há evidência e controles estruturais.
