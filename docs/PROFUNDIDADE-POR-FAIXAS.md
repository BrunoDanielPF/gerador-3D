# Profundidade por faixas e seleção conservadora

Estudo E02 de 11/12/2026. O ensaio testa uma deformação de profundidade que conserva a projeção frontal e utiliza três vistas cardinais adicionais. A seleção com proteção geométrica apresentou ganhos locais nos controles de imagem única do gato e da capivara. Esses ganhos não se transferiram de forma suficiente aos mestres multivista atuais; nenhuma alteração foi aplicada ao gerador de produção ou à pintura.

## Hipótese e protocolo

Três faixas gaussianas sobrepostas, centradas em 25%, 55% e 85% da altura, controlam a profundidade ao longo dos raios da câmera frontal. São faixas de altura, sem identificação semântica de cabeça, carroceria ou rodas. As posições projetadas dos vértices permanecem fixas na frente. A base é protegida e o deslocamento máximo é limitado a 5% da maior extensão do objeto.

Os coeficientes, entre −0,35 e +0,35, são ajustados apenas pelas máscaras lateral esquerda, traseira e lateral direita. O ajuste utiliza uma cópia de 8.000 faces para cálculo, a 128 px; a saída conserva todas as faces da malha original e é avaliada a 512 px. Esse proxy de cálculo não impõe low poly ao resultado. As quatro vistas oblíquas ficam fora do ajuste e da seleção de intensidade.

O critério reservado exige redução média de contorno de pelo menos 5% e 0,2 px. Nenhuma das oito vistas pode perder mais de 0,005 de IoU ou aumentar o erro de contorno em mais de 5%. A projeção frontal, faixa inferior, orientação e área dos triângulos também são verificadas. Esses critérios não certificam detalhes anatômicos, ausência de interseções ou profundidade física real.

Os primeiros controles reutilizam as malhas TripoSR do [benchmark de motores](MOTORES-E-PROFUNDIDADE.md). A inferência dessas malhas recebeu somente a frente; este novo refinamento recebe também três silhuetas cardinais. Portanto, o ganho não deve ser atribuído apenas à troca de algoritmo, sem reconhecer as referências adicionais. Os erros desta rodada usam quatro oblíquas, enquanto a rodada anterior usava sete vistas reservadas; as médias não são diretamente intercambiáveis.

## Ajuste inicial e sensibilidade

Foram ajustados quatro controles, com intensidades predefinidas de 50% e 100%. A capivara passou nos critérios locais nas duas intensidades. O gato e o baú melhoraram nas oblíquas, mas pioraram a traseira. O pescador teve ganho insuficiente.

O teste de sensibilidade repetiu os quatro ajustes com máscaras cardinais contraídas e expandidas em dois pixels, mantendo câmeras e referências de avaliação fixas. Na capivara com máscara expandida, houve melhora de contorno, mas um triângulo foi invertido. Esse resultado foi recusado: uma média favorável não compensa dano à superfície.

## Seleção pela geometria e pelo treinamento

Uma nova proteção avalia intensidades efetivas de 50%, 25%, 12,5% e 6,25%, nessa ordem. A primeira candidata precisa preservar a geometria, melhorar a média de IoU das três vistas cardinais e respeitar seus limites individuais de regressão, com renderização da malha completa a 512 px. Se nenhuma passar, o controle é mantido. Somente depois dessa escolha são avaliadas as oblíquas.

A regra foi desenvolvida após os diagnósticos iniciais, sobre casos conhecidos. Trata-se de exploração de desenvolvimento, não de validação independente. A escolha de intensidade não utiliza as métricas das oblíquas.

Erro médio de contorno nas quatro oblíquas, com o ajuste original:

| Controle de imagem única | Antes | Depois da proteção | Ganho | Critério local |
| --- | ---: | ---: | ---: | --- |
| Pescador | 7,433 px | 7,352 px | 1,1% | Insuficiente |
| Gato | 11,918 px | 11,207 px | 6,0% | Passou |
| Capivara | 14,392 px | 13,150 px | 8,6% | Passou |
| Baú | 6,311 px | 6,215 px | 1,5% | Insuficiente |

Gato e capivara passaram também nos dois ajustes com perturbação das máscaras: ganhos de 5,6–6,1% e 6,6–8,6%, respectivamente, incluindo o recorte original. A proteção reduziu a intensidade na capivara expandida e recusou a variante com triângulo invertido. A projeção frontal foi preservada e não houve novas inversões ou colapsos nas candidatas selecionadas. Isso comprova apenas robustez local a essas perturbações.

![Capivara experimental: referência, controle, ajuste original e ajuste com máscara expandida protegido](images/depth-bands/capy-guard.webp)

Comparações completas com proteção: [pescador](images/depth-bands/fisher-guard.webp), [gato](images/depth-bands/cat-guard.webp), [baú](images/depth-bands/chest-guard.webp). A aparência cinza documenta somente a geometria; não houve novo ensaio de pintura.

## Transferência aos mestres multivista atuais

O mesmo ajuste e a mesma seleção foram executados nas quatro malhas densas `model-high.glb`, preservando seus arquivos, coordenadas e câmeras. Não houve nova inferência, reenquadramento ou redução de faces. As candidatas mantiveram estabilidade nas oito vistas e integridade geométrica, mas não atingiram ganho suficiente:

| Mestre multivista atual | Antes | Depois | Decisão |
| --- | ---: | ---: | --- |
| Pescador | 5,345 px | 5,307 px | Ganho inferior a 1% |
| Gato | 4,811 px | 4,835 px | Sem ganho |
| Capivara | 5,330 px | 5,296 px | Ganho inferior a 1% |
| Baú | 3,698 px | 3,698 px | Sem ganho |

![Pescador atual: referência, mestre multivista e ajuste por faixas recusado](images/depth-bands/fisher-dense.webp)

Outros mestres atuais: [gato](images/depth-bands/cat-dense.webp), [capivara](images/depth-bands/capy-dense.webp), [baú](images/depth-bands/chest-dense.webp).

## Decisão e próximos experimentos

O campo por faixas e a seleção conservadora ficam disponíveis como ferramentas de pesquisa. Não foram integrados ao caminho padrão: uma melhora nos controles de imagem única não equivale a uma melhora dos mestres atuais. A duplicação de olhos, a forma do focinho, a definição do estepe e as emendas de pintura continuam pendentes.

O próximo ensaio de forma deve localizar o erro interno por componente nas malhas densas e testar deslocamentos regionais orientados por profundidade e correspondências, em vez de ampliar novamente o mesmo fator global. O campo deverá demonstrar ganho em detalhes internos e nas oblíquas, além do contorno externo. A pintura em E03 precisa permanecer isolada da deformação para medir as duas perdas separadamente. Um objeto novo reservado continua necessário antes de promover uma estratégia como padrão.

## Artefatos e validação

- [Ajuste por faixas](../scripts/experiment_projective_bands.py), [sensibilidade](../scripts/stress_projective_bands.py), [seleção protegida](../scripts/guard_projective_bands.py) e [mestres multivista](../scripts/experiment_dense_bands.py).
- [Dados do ajuste](experimentos/depth-bands-bands-2026-12-11.json), [sensibilidade](experimentos/depth-bands-stress-2026-12-11.json), [proteção](experimentos/depth-bands-guard-2026-12-11.json) e [mestres atuais](experimentos/depth-bands-dense-2026-12-11.json).
- [Publicação reproduzível](../scripts/publish_depth_bands.py) e [fontes/hashes das imagens reais](images/depth-bands/sources.json). Os manifestos verificam entradas e código; os controles originais permaneceram inalterados.
- 314 testes Python, 32 JavaScript e verificação sintática JavaScript aprovados. A rodada não valida animação, exportação adicional em Godot ou ausência de interseções.


O experimento regional seguinte está apresentado em [Diagnóstico regional e consistência entre vistas](DIAGNOSTICO-REGIONAL-E-CONSISTENCIA.md), incluindo candidatas recusadas e a auditoria condicional independente de malha e pintura.
