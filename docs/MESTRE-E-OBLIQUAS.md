# Forma do mestre e pintura oblíqua: pilotos e validação

Rodada de 11/12/2026, após E00. Foram implementados e executados quatro experimentos: deformação suave do mestre, seleção coerente de fontes oblíquas, reconstrução neural regional e transferência limitada dessa superfície para o mestre. **Nenhuma variante foi aplicada ao padrão.** Há ganhos locais pequenos e uma melhora de métrica que não preserva todos os elementos; a duplicação facial continua pendente.

O pescador permanece como exemplo principal do README. Gato, capivara e baú continuam como controles conhecidos de desenvolvimento. Não houve teste cego nem demonstração de generalização para uma imagem inédita.

## 1. Deformação do mestre nas quatro classes

Três faixas suaves de altura controlam escala horizontal e profundidade, com seis parâmetros limitados a ±8%. A altura dos vértices fica fixa, as câmeras são as mesmas da E00 e o ajuste usa apenas as quatro cardinais. A avaliação ocorre nas quatro oblíquas, sobre o mestre denso efetivamente deformado, não somente sobre o proxy de otimização.

O filtro experimental exige ganho reservado de pelo menos 5% e 0,2 px, sem regressão relevante em nenhuma vista, além de convergência e verificações de deformação. Esse filtro não é o critério de promoção global de E00/E01.

| Caso | Mudança relativa no erro reservado | Decisão |
| --- | ---: | --- |
| Pescador | +0,69% de erro | Recusado |
| Gato | 0%; identidade mantida | Sem ganho |
| Capivara | −0,69% de erro | Ganho abaixo do mínimo |
| Baú | +19,21% de erro | Recusado |

![Pescador: deformação do mestre, sem promoção](images/master-obliques/fisher-shape.webp)

![Capivara: deformação do mestre, ganho insuficiente](images/master-obliques/capy-shape.webp)

Os mestres permaneceram fechados/orientados, com topologia preservada e sem novos triângulos invertidos ou colapsados segundo a verificação local. Isso não comprova ausência de auto-interseções. A deformação global por faixas mostrou-se insuficiente para corrigir os detalhes faciais.

## 2. Pintura com novas fontes oblíquas

A pintura foi testada separadamente na geometria original do LOD 0. Cada divisão usa as quatro cardinais e duas oblíquas de um lado; as duas oblíquas do lado oposto avaliam a mudança. Algumas referências já condicionam a textura antiga, especialmente na capivara: a reserva é da nova seleção de fontes, não de toda a pipeline.

O algoritmo escolhe uma fonte coerente por região geométrica conectada, com visibilidade pelo primeiro encontro de raios, duas observações compatíveis e limite de diferença de cor. Só uma fonte oblíqua vencedora pode alterar os texels. A mistura é de 50%, limitada a 0,06 por canal; não há síntese de cor nova. Marcas escuras, bordas, regiões sem observação e hipóteses de cabeça habilitadas ficam protegidas. Essas regiões não equivalem a segmentação semântica perfeita.

| Caso | Texels alterados: divisão esquerda / direita | Resultado nas vistas excluídas |
| --- | ---: | --- |
| Pescador | 35.278 / 21.372 | Pequena piora; filtro de estabilidade também falha |
| Gato | 9.096 / 8.323 | Pequena piora |
| Capivara | 2.549 / 1.315 | Sem ganho útil |
| Baú | 131 / 604 | Efeito praticamente nulo |

Todas as variantes foram recusadas. O ganho exigido antes da avaliação era pelo menos 0,5% relativo e 0,0002 absoluto no erro RGB reservado, sem piora acima de 1% em qualquer vista. Esse é um filtro experimental conservador; RGB sozinho não confirma nitidez ou identidade de partes.

![Pescador: referência, pintura anterior e ensaio nas vistas excluídas](images/master-obliques/fisher-paint-left.webp)

![Gato: pintura nas vistas excluídas](images/master-obliques/cat-paint-left.webp)

![Baú: controle de pintura oblíqua](images/master-obliques/chest-paint-left.webp)

Geometria e UVs permaneceram idênticas; pixels protegidos e sem observação ficaram exatamente iguais. Foi corrigido no piloto o uso indevido de detecções antigas de cabeça em objetos sem análise de cabeça habilitada. Isso evita que uma hipótese falsa de cabeça cubra o baú inteiro e transforme uma execução sem edição em aparente sucesso.

**Conclusão desta etapa:** acrescentar fontes não resolve uma correspondência geométrica/câmera incorreta. A arquitetura de aparência única no mestre (E03) ainda não foi implementada; este ensaio é uma exploração da seleção de fontes que a precede.

## 3. Reconstrução neural de uma região

Foi testada uma mudança maior: executar Hunyuan3D-2mv Turbo sobre recortes reais da cabeça, com escala comum entre os recortes. Há duas inferências novas: quatro cardinais no pescador e três na capivara. Não foi inventada uma vista traseira ausente. O pré-processador do motor aceita os índices das vistas fornecidas; a experiência com três vistas permanece explicitamente experimental.

Um contrato verifica identidade e consistência de extensão das máscaras, mas não prova que todas descrevam os mesmos componentes. Gato foi recusado por identidade ambígua e baú por ausência de evidência de rosto. Aumentar o rosto na entrada não cria informação original de imagem; testa a distribuição de capacidade do modelo sobre uma região menor.

As inferências originais levaram aproximadamente **97 s no pescador e 85 s na capivara**, incluindo carregamento, geração, limpeza e exportação bruta dessa execução. Picos alocados PyTorch: **2.514 MiB / 2.451 MiB**; não representam toda a VRAM do driver. A comparação corrigida reaproveita essas malhas, sem nova inferência.

### Correção do controle e interpretação das métricas

O primeiro controle usava interseção de máscaras para recortar faces da cabeça antiga. Isso introduziu cortes e favoreceu artificialmente a candidata; essa comparação foi descartada. O resultado final usa uma superfície superior contínua, com corte por altura do pescoço e componente conectado, sem remoção de faces internas por projeção de máscaras. O pescoço permanece aberto nesse controle de análise, não é uma peça pronta para montagem.

Ambas as cabeças recebem somente translação/escala uniforme, ajustadas pelas mesmas cardinais e com o mesmo orçamento. As câmeras ficam fixas. A comparação final é:

| Região | Erro reservado: controle contínuo → regional | Interpretação |
| --- | ---: | --- |
| Pescador | 10,900 → 10,100 px (−7,3%) | Ganho médio, mas regressões em outras vistas e geometria extra sob o queixo; recusado |
| Capivara | 11,021 → 8,429 px (−23,5%) | Passa na métrica da máscara, mas perde orelhas/acessórios; recusado como cabeça completa |

![Pescador: comparação regional com controle corrigido](images/master-obliques/fisher-regional-head.webp)

![Capivara: métrica favorável não preserva os elementos](images/master-obliques/capy-regional-head.webp)

A pontuação da capivara **não significa melhora de 23,5% da cabeça completa**: a máscara exclui componentes, enquanto o controle superior pode incluí-los. A inspeção visual registrou essa incompatibilidade. O filtro de contorno aprovou apenas sua própria medida; não houve aprovação visual nem montagem no corpo. A inspeção foi realizada sobre os renders durante o desenvolvimento, não por um crítico semântico automatizado validado.

## 4. Transferência limitada para preservar o mestre

Em vez de trocar a cabeça inteira, a superfície regional foi usada como uma proposta de deslocamento normal em uma região do mestre original. A distância ao alvo e a compatibilidade das normais limitam o suporte; oito passos de suavização no grafo reduzem variações, com fronteira fixa e deslocamento máximo de 3% da extensão regional, multiplicado pelas intensidades de 25%/50%.

Tudo fora da região selecionada ficou exatamente igual, com as mesmas faces. Isso preserva partes externas à hipótese regional, sem afirmar que essa hipótese identifica perfeitamente cada orelha/acessório.

A avaliação usa agora o **mestre completo**, comparado à transparência completa da referência em uma janela ampliada da cabeça. Assim, orelhas e acessórios presentes na janela também contam. Essa medida é diferente da comparação com máscaras regionais da seção anterior; os percentuais não devem ser comparados diretamente.

| Caso | Erro reservado na janela da cabeça: original / 25% / 50% | Decisão |
| --- | ---: | --- |
| Pescador | 3,087 / 3,078 / 3,058 px | Melhor variante: −0,94%, abaixo do mínimo |
| Capivara | 4,115 / 4,119 / 4,120 px | Pequena piora |
| Gato / baú | Não executado | Sem identidade/região compatível para essa transferência |

O filtro exige redução de pelo menos 3% e 0,1 px, estabilidade das janelas e da silhueta completa, preservação externa e verificação local da malha. Nenhuma variante passou.

![Pescador: mestre completo e transferências limitadas](images/master-obliques/fisher-transfer.webp)

## Decisão e próximos passos

Foram executados quatro ajustes de mestre, oito ensaios de pintura, duas inferências regionais e quatro transferências de forma. Os quatro modelos participaram das verificações; as abstenções regionais são limitações registradas, não prova de generalização. Nenhum LOD entregue, pintura atual ou mestre de origem foi substituído. Os contatos não manifold dos LODs menores do gato, encontrados em E00, continuam como pendência separada.

Os resultados não sustentam promover os novos métodos. A próxima prioridade é definir regiões equivalentes e verificar presença dos componentes antes de usar uma pontuação de máscara. Depois, correspondências internas/correção assistida em E02/E04 e benchmark de motor alternativo em E01 podem separar melhor erro de reconhecimento, capacidade do reconstrutor e erro de calibração. A pintura oblíqua depende desse encaixe; misturar fontes adicionais ainda não trouxe ganho reservado.

## Reprodução e validação

```powershell
./.venv/Scripts/python.exe scripts/experiment_master_obliques.py --output data/experiments/NOVO-MESTRE-OBLIQUAS
./.venv/Scripts/python.exe scripts/experiment_regional_head.py --output data/experiments/NOVAS-CABECAS --allow-face-core-study
./.venv/Scripts/python.exe scripts/experiment_regional_head.py --output data/experiments/NOVA-AVALIACAO-CABECAS --reuse-generated data/experiments/NOVAS-CABECAS --allow-face-core-study
```

Os comandos exigem controles/máscaras locais e os relatórios E00. A transferência e a publicação desta rodada usam caminhos de experimento explicitamente fixados em seus scripts; para outra rodada, atualizar esses caminhos antes de executar. Os resultados completos atuais estão em `master-obliques-v4`, `regional-head-v1` (inferências), `regional-head-v3` (controle corrigido) e `regional-transfer-v1`.

[Relatórios e medidas compactados](experimentos/master-obliques-2026-12-11.json); procedência em `images/master-obliques/sources.json`. Os fontes e controles são verificados por hash na publicação; os GLBs e pesos completos permanecem fora do Git. Foram publicadas 18 imagens reais de ensaios e recortes, sem síntese de imagens para aparentar melhoria.

Validação: **258 testes Python passaram**, incluindo deformação limitada, preservação de altura/topologia/regiões, fontes incompatíveis, separação de objetos sem rosto, consistência dos recortes e controle contínuo sem cortes por máscara. Interface sem mudanças; os 30 testes JavaScript também foram executados nesta rodada.

Continuação: [regiões com componentes e três novas inferências](REGIOES-E-COMPONENTES.md). O modo facial legado agora exige a opção explícita acima; os artefatos e números históricos desta página permanecem os da execução original, sem recalcular sua procedência com código novo.
