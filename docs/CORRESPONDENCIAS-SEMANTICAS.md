# Estudo de correspondências semânticas e forma

**Execução:** 11/12/2026 · **Controles:** pescador, gato, capivara e baú · **Estado:** diagnóstico implementado; deformações recusadas.

## Objetivo e protocolo

O estudo investiga se correspondências explícitas de olhos e focinho permitem distinguir erro de identificação, desacordo de projeção e limitação da superfície reconstruída. O protocolo contém três avaliações separadas:

1. Triangulação livre de um ponto 3D pelas observações frontais/laterais, com previsão de sua posição nas oblíquas.
2. Encaixe do mesmo ponto em uma superfície visível da cabeça, sem alteração das câmeras ou da geometria.
3. Registro diagnóstico da projeção pela silhueta e ensaio de deformação limitada, com validação nas oblíquas.

O conjunto contém **40 observações 2D e dez identidades de pontos**, distribuídas entre três personagens. O baú atua como controle sem rosto. São anotações assistidas por inspeção visual do agente sobre as referências originais ampliadas, com incerteza declarada de ±2 px. Não são previsões de um detector, marcações confirmadas pelo usuário ou verdade anatômica independente. A revisão dos recortes confirmou a posição aproximada das marcas; a equivalência entre desenhos permanece uma hipótese testada.

As identidades incluem dois olhos por personagem, ponta do nariz no pescador/gato e duas narinas na capivara. Centros de caixas de focinho foram excluídos como pontos anatômicos. Vistas sem observação inequívoca não receberam um ponto inventado. Os rótulos `plus_x/minus_x` identificam hipóteses de correspondência a partir da posição frontal e do perfil visível.

O arquivo [de anotações e hashes](annotations/head-landmarks-v1.json) registra cada observação. Os pontos da frente e das laterais entram no ajuste; os pontos das duas oblíquas ficam reservados para avaliação. Os controles de deformação são selecionados **somente pela evidência de treinamento**. Nenhuma localização reservada escolhe identidades, pontos 3D, parâmetros de registro ou intensidades de deformação.

## Separação entre projeção e superfície

O ponto livre é ajustado sem a restrição de pertencer à malha. O ponto de superfície deve estar sobre uma região visível da cabeça. Uma previsão livre consistente, acompanhada de erro alto na superfície, indica que o encaixe da malha merece investigação. Erro livre alto também pode decorrer de câmera, desenho ou anotação; esse resultado não identifica isoladamente qual dos três está incorreto.

O encaixe de superfície utiliza uma aproximação de até 8.000 triângulos da região superior conectada, com corte na altura do pescoço. As renderizações e os ensaios de deformação usam o mestre denso. O ponto ajustado é uma âncora de correspondência: **não comprova a detecção do relevo real de um olho ou nariz na malha**.

A sensibilidade das previsões foi medida perturbando somente os pontos de treinamento em ±2 px nos eixos da imagem. As regras de consistência livre exigem triangulação estável, erro de treinamento máximo de 4 px, previsão reservada máxima de 6 px e sensibilidade máxima de 4 px. A visibilidade da âncora na vista reservada é conferida separadamente.

## Registro local pela silhueta

Foi testado um ajuste limitado do plano de imagem: translação de até 8 px em cada eixo e escala entre 94% e 106%, em torno da região da cabeça. O objetivo usa apenas a sobreposição das silhuetas. Não utiliza olhos, nariz ou narinas.

O registro também usa **as silhuetas das oblíquas**; portanto, somente seus pontos faciais estão reservados. Este protocolo não representa uma validação completamente independente das imagens. O ajuste corresponde a uma variação local de projeção/focal e ponto principal, sem estimar poses físicas completas. A posição da câmera permanece a referência da análise de visibilidade.

| Caso | Observações reservadas | Erro mediano da previsão livre: fixo → registrado | Trilhas livres consistentes após registro | Trilhas também válidas na superfície visível |
| --- | ---: | ---: | ---: | ---: |
| Pescador | 6 | 7,215 → 4,904 px | 1/3 | 0/3 |
| Gato | 6 | 9,409 → 8,194 px | 1/3 | 1/3 |
| Capivara | 6 | 17,670 → 12,097 px | 0/4 | 0/4 |
| Baú | 0 | Não aplicável | Não aplicável | Não aplicável |

**Resultado sustentado:** o registro reduziu a mediana da previsão livre nos três personagens. **Limite:** a ponta do nariz do gato piorou nas duas oblíquas, de 16,99/11,63 para 23,44/14,19 px. Uma melhora da mediana não valida todas as marcas nem demonstra ganho de forma ou pintura. O focinho não obteve uma correspondência de superfície validada nos três personagens.

Nas imagens de entrada, verde indica a observação assistida; vermelho e azul indicam previsões livres reservadas antes/depois do registro. Os pontos de treinamento aparecem apenas em verde.

![Pescador: correspondências observadas e previstas](images/semantic-correspondences/fisher-correspondences.webp)

![Gato: correspondências observadas e previstas](images/semantic-correspondences/cat-correspondences.webp)

![Capivara: desacordo persistente entre vistas](images/semantic-correspondences/capy-correspondences.webp)

## Ensaios de forma

O pescador forneceu três controles com triangulação estável no treinamento e uma hipótese de âncora de superfície: dois olhos e ponta do nariz. Esses controles permitiram executar **duas variantes diagnósticas**, com intensidades de 25% e 50%. As falhas reservadas não foram usadas para selecionar ou excluir controles.

O campo de deslocamento usa funções gaussianas, limite de 3% da extensão da cabeça e transição até zero na fronteira inferior. Os vértices externos à região superior conectada permaneceram exatamente iguais. Topologia, faces colapsadas/invertidas, visibilidade e estabilidade dos contornos global/local foram conferidas. Esses testes não certificam ausência de autointerseção.

| Pescador | Erro mediano das âncoras reservadas | Topologia e exterior preservados | Contorno local estável | Âncoras reservadas visíveis | Decisão |
| --- | ---: | --- | --- | --- | --- |
| Controle registrado | 5,883 px | Referência do ensaio | Referência do ensaio | Insuficientes | Controle |
| Deformação 25% | 5,966 px | Sim | Não | Não | Recusada |
| Deformação 50% | 6,081 px | Sim | Não | Não | Recusada |

O erro das âncoras de superfície é uma medida diferente da previsão livre da tabela anterior. Não devem ser comparados como uma única sequência de ganho. A avaliação também exige redução de 20% na mediana, erro absoluto máximo de 6 px, nenhuma observação piorando mais de 2 px e evidência nas duas oblíquas.

No gato, o nariz não encontrou uma superfície conjuntamente visível nas vistas de treinamento. Na capivara, as duas narinas ultrapassaram a tolerância de treinamento. Sem controles compatíveis de olho **e** focinho, esses casos se abstiveram da deformação. O baú não recebeu registro facial ou tentativa de alteração.

![Pescador: referência, controle e duas deformações recusadas](images/semantic-correspondences/fisher-shape-mobile.webp)

[Comparação completa das deformações do pescador](images/semantic-correspondences/fisher-shape-comparison.webp).

As comparações de registro abaixo usam **a mesma geometria densa**, com projeções diferentes; não representam reconstruções melhores:

![Pescador: mesma malha com duas projeções](images/semantic-correspondences/fisher-comparison.webp)

![Gato: mesma malha com duas projeções](images/semantic-correspondences/cat-comparison.webp)

![Capivara: mesma malha com duas projeções](images/semantic-correspondences/capy-comparison.webp)

![Baú: controle preservado sem hipótese facial](images/semantic-correspondences/chest-comparison.webp)

## Decisões técnicas

| Estratégia | Evidência desta rodada | Situação |
| --- | --- | --- |
| Identidades explícitas e vistas reservadas | Permitem medir desacordos que caixas de focinho e contagem de marcas ocultavam | Instrumentação implementada e testada |
| Registro limitado pela silhueta | Reduz mediana da previsão livre, mas produz regressões específicas | Diagnóstico; sem adoção no gerador |
| Deformação gaussiana por correspondências | Duas variantes preservam topologia/exterior, mas falham em forma local e visibilidade | Recusada |
| Remoção automática de olhos duplicados | Correspondências de focinho insuficientes | Sem aplicação |

**Etapa prioritária:** investigar ajuste conjunto de poses/pontos com referência frontal fixada para remover ambiguidades de escala, usando as cardinais para ajuste e as oblíquas para avaliação. A calibração deve considerar visibilidade e manter separadas a ponta do nariz, as narinas e o volume do focinho. Uma alternativa em E01 é comparar outro motor sob o mesmo protocolo, antes de ampliar o orçamento de malha. A aparência coerente no mestre (E03) depende de um encaixe validado; animação permanece posterior.

Não houve inferência neural nova, alteração de textura, substituição de mestre/LOD ou mudança do fluxo padrão. A rodada demonstra limites de correspondência e registro neste conjunto conhecido; não constitui validação em imagens inéditas nem diagnóstico de limitação da GPU.

## Reprodução e validação

```powershell
./.venv/Scripts/python.exe scripts/experiment_semantic_correspondences.py --annotations docs/annotations/head-landmarks-v1.json --bundles data/experiments/head-bundles-v1 --output data/experiments/NOVAS-CORRESPONDENCIAS
./.venv/Scripts/python.exe scripts/publish_semantic_correspondences.py --experiment data/experiments/NOVAS-CORRESPONDENCIAS
```

Requer controles locais E00, máscaras da rodada de componentes e os relatórios de extração regional `regional-bundle-v3`. A avaliação final é `semantic-correspondences-v3`; v1/v2 foram versões preliminares do protocolo, sem novas inferências neurais. As duas variantes de intensidade são as mesmas no ensaio final.

[Relatórios, medições e hashes](experimentos/semantic-correspondences-2026-12-11.json) · [Procedência das dez imagens](images/semantic-correspondences/sources.json).

**Validação automatizada:** 282 testes Python e 30 JavaScript passaram. Os novos testes verificam independência das observações reservadas, oclusão, contratos de anotação, limites do registro, coerência da matriz de projeção, deslocamento limitado e critérios de aprovação da forma. A única advertência Python é de depreciação de uma dependência Starlette.
