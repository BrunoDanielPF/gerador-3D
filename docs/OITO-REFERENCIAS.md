## Quatro ou oito referências

O ensaio utilizou oito renders de cada uma das quatro malhas conhecidas. O controle Hunyuan 2mv Turbo recebeu as quatro cardinais. Uma variante experimental recebeu os oito renders, com o vetor de posição de cada diagonal calculado pela média dos vetores cardinais vizinhos. Essa interpolação é uma hipótese sem treinamento adicional. Outra variante manteve a malha de quatro entradas e ajustou somente escala e translação pelas oito silhuetas.

A avaliação usou oito câmeras adicionais por objeto, deslocadas em 22,5° em torno do eixo vertical. As dimensões da origem são conhecidas, a orientação é fixa e o ajuste não utiliza esses novos ângulos. A tabela mostra erro médio de contorno em pixels a 512 px. Valores menores são melhores.

| Controle | Quatro entradas | Oito entradas | Quatro entradas e oito silhuetas | Ângulos com piora no último ajuste |
| --- | ---: | ---: | ---: | ---: |
| Pescador | 2,437 | 2,627 | 2,370 | 0/8 |
| Gato | 2,530 | 2,427 | 2,551 | 4/8 |
| Capivara | 2,120 | 2,779 | 2,099 | 2/8 |
| Baú | 4,975 | 5,779 | 4,123 | 2/8 |

![Origem e reconstruções com quatro e oito entradas](images/eight-input/comparison.jpg)

O erro de posição mede a distância entre os pontos visíveis e a origem, dividida pela maior dimensão da malha de referência. Cada par usa o interior comum às três projeções, com erosão de dois pixels. A cobertura muda entre os dois ensaios. Os valores abaixo são percentuais dessa dimensão.

| Controle | Quatro → oito entradas | Quatro → oito silhuetas |
| --- | ---: | ---: |
| Pescador | 1,507 → 1,734 | 1,504 → 1,489 |
| Gato | 1,640 → 1,730 | 1,655 → 1,671 |
| Capivara | 1,350 → 2,274 | 1,357 → 1,346 |
| Baú | 5,568 → 6,155 | 5,610 → 5,894 |

![Posicionamento da mesma geometria pelas quatro ou oito silhuetas](images/eight-input/placement.jpg)

A interpolação piorou a posição nos quatro controles. O ajuste da malha preservada reduziu o erro de contorno do baú em 17,1%, acompanhado de aumento de 5,1% no erro de posição. No pescador, a redução de 0,066 px ficou abaixo do mínimo de 0,2 px. Nenhuma estratégia foi promovida.

As quatro inferências levaram de 114 a 117 segundos cada. A suíte Python passou em 340 testes. As medidas são de geometria em controles sintéticos derivados de ativos existentes. Não validam pintura, correspondências faciais ou fidelidade aos desenhos. A próxima hipótese usa diagonais para identificar regiões incompatíveis e limitar ajustes locais com evidência de visibilidade.

Os scripts benchmark_eight_inputs.py, evaluate_eight_inputs.py e eight_view_placement.py executam a sequência em scripts/. Os nomes de vistas nos relatórios indicam o ângulo de partida antes do deslocamento. [Métricas de geração](images/eight-input/metrics.json) e [métricas de posicionamento](images/eight-input/placement.json).
## Correção local pela silhueta visível

A malha de quatro entradas recebe deslocamentos calculados a partir da primeira superfície visível nas bordas. O método aceita a borda mais próxima até 12 pixels quando as direções locais concordam (produto escalar acima de 0,8). Uma grade 3D suaviza os deslocamentos e limita o gradiente. A suavização pode alcançar superfícies próximas. Não há identificação semântica das peças.

Nos controles conhecidos, oito vistas orientam a correção e oito ângulos intermediários medem o resultado. A distância é relativa à maior dimensão da origem, no interior comum das três projeções. O denominador foi recalculado para este par.

| Caso | Contorno (px) | Posição da superfície |
| --- | ---: | ---: |
| Pescador | 2,437 → 1,738 | 1,501% → 1,149% |
| Gato | 2,530 → 1,899 | 1,654% → 1,410% |
| Capivara | 2,120 → 1,477 | 1,354% → 1,171% |
| Baú | 4,975 → 2,764 | 5,581% → 5,238% |

As duas métricas melhoraram nos 32 ângulos. O primeiro ensaio inverteu um triângulo do gato. Aplicar a mesma translação aos três vértices afetados e reavaliar os vizinhos eliminou essa inversão. Na repetição, nenhuma face originalmente válida inverteu ou colapsou, inclusive na simulação float32. Permanecem duas faces de área zero no controle de entrada do pescador e quatro no da capivara. A verificação não certifica ausência de autointerseções.

![Controles conhecidos antes e depois](images/eight-input/flow.jpg)

Nas pranchas originais não há vistas intermediárias independentes. O teste alternou as quatro vistas usadas para ajustar e as quatro usadas para medir. As câmeras anteriores já consideram o mestre original. O protocolo também muda a quantidade de silhuetas disponíveis e não permite isolar o efeito da inconsistência dos desenhos.

| Caso | Ajuste cardinal, avaliação diagonal (px) | Ajuste diagonal, avaliação cardinal (px) |
| --- | ---: | ---: |
| Pescador | 5,345 → 5,284 | 2,327 → 2,320 |
| Gato | 4,811 → 4,743 | 3,246 → 3,238 |
| Capivara | 5,330 → 5,127 | 3,469 → 3,482 |
| Baú | 3,698 → 3,912 | 2,927 → 3,382 |

![Pranchas originais em vistas excluídas do ajuste local](images/eight-input/drawings.jpg)

A variante cardinal do baú apresentou cinco inversões após quatro tentativas de correção e foi recusada. O ganho nas outras pranchas ficou abaixo do critério de 10%. Nenhum candidato foi aplicado à produção. A comparação não mede pintura ou detalhes internos do rosto. A etapa seguinte requer repetir a divisão 4+4 nos controles conhecidos e limitar ajustes nas regiões sem concordância entre vistas.

[Dados dos controles](images/eight-input/flow.json) e [dados dos desenhos](images/eight-input/drawings.json). Reprodução com scripts/evaluate_silhouette_flow.py e scripts/evaluate_flow_drawings.py. Dois testes específicos verificam identidade sob silhueta exata e expansão projetada sem deslocamento da região traseira distante.

### Controle adicional com quatro vistas de ajuste

A repetição com --known reduziu o contorno médio nos dois sentidos. Com ajuste cardinal e avaliação diagonal, o erro caiu de 2,332 para 2,001 px no pescador, 2,436 para 2,127 no gato, 2,122 para 1,737 na capivara e 4,614 para 2,913 no baú. O inverso também melhorou as quatro médias, mas o posicionamento inicial já utilizava as cardinais. A separação vale para a correção local. A quantidade de vistas sozinha não explica a diferença para os desenhos. Investigar calibração e concordância local antes de adotar a técnica.

[Dados do controle adicional](images/eight-input/split.json) e [renders](images/eight-input/split.jpg).

## Compensação de enquadramento antes da deformação

O ajuste robusto estima por vista duas translações limitadas a seis pixels e uma escala limitada a ±3,5%. Subtrai a componente normal desse movimento antes de calcular o deslocamento 3D. As câmeras de avaliação permanecem fixas. A hipótese cobre deslocamento e zoom, sem corrigir perspectiva ou orientação.

Erro médio de contorno nas pranchas, em pixels. Cada coluna compara o método local anterior com a compensação experimental antes da proteção.

| Objeto | Cardinais → diagonais | Diagonais → cardinais |
| --- | ---: | ---: |
| Pescador | 5,284 → 5,329 | 2,320 → 2,358 |
| Gato | 4,743 → 4,726 | 3,238 → 3,186 |
| Capivara | 5,127 → 5,141 | 3,482 → 3,479 |
| Baú | 3,912 → 4,051 | 3,382 → 3,411 |

A compensação piorou as oito médias dos controles conhecidos em relação ao ajuste local anterior. No baú conhecido, o erro diagonal subiu de 2,913 para 4,044 px. O resultado é compatível com a remoção de parte do sinal geométrico útil. Variante recusada.

A proteção do ensaio devolve a malha original quando persistem inversões ou colapsos de faces antes válidas, inclusive na simulação float32. Na repetição das oito combinações das pranchas, somente o ajuste cardinal do baú acionou a proteção. Duas inversões persistiram na tentativa. Os 186.596 vértices retornaram à posição original e as quatro medições coincidiram com o controle, com média de 3,698 px. A proteção não verifica autointerseções nem impede piora visual sem inversão.

![Pranchas com proteção contra inversões](images/eight-input/guarded-residual-drawings.jpg)

[Ensaio inicial](images/eight-input/residual-drawings.json), [controle conhecido](images/eight-input/residual-split.json) e [repetição protegida](images/eight-input/guarded-residual-drawings.json). O comando scripts/evaluate_flow_drawings.py --compensate reproduz o ensaio protegido. Três testes específicos passaram, incluindo um deslocamento e zoom conhecidos com saliência local.

## Concordância entre vistas

Cada vista contribui com um campo separado de deslocamentos da primeira superfície visível. Dois campos precisam apontar em direções compatíveis na mesma região da grade. O peso cresce entre cossenos de 0,25 e 0,75 e depende do suporte local. Uma direção oposta com suporte forte pode vetar a correção. Proximidade na grade não comprova identidade da peça.

O primeiro ensaio aplicou o peso diretamente nos vértices, após limitar o gradiente. A proteção devolveu a malha original em cinco de oito tentativas nas pranchas. A segunda versão aplica o peso na grade antes de limitar o gradiente e interpolar. As oito tentativas nas pranchas passaram na verificação de orientação das faces. O controle sintético do gato ainda exigiu retorno à origem no ajuste diagonal.

| Prancha | Ajuste cardinal → erro diagonal em px | Ajuste diagonal → erro cardinal em px | Vértices sem suporte, nas duas tentativas |
| --- | ---: | ---: | ---: |
| Pescador | 5,345 → 5,268 | 2,327 → 2,280 | 27,4% e 33,8% |
| Gato | 4,811 → 4,785 | 3,246 → 3,217 | 77,2% e 71,0% |
| Capivara | 5,330 → 5,263 | 3,469 → 3,418 | 78,0% e 67,1% |
| Baú | 3,698 → 3,689 | 2,927 → 3,129 | 85,9% e 65,4% |

Sete médias melhoraram em relação à malha inicial, mas 11 das 32 vistas individuais pioraram. Nenhuma das oito médias atingiu 10% de redução. O critério de concordância também perdeu parte do ganho anterior nos controles conhecidos. A fração de vértices depende da densidade da malha e não mede área. A estratégia permanece experimental.

![Comparação nas pranchas](images/eight-input/grid-guarded-drawings.jpg)

[Primeira tentativa](images/eight-input/consensus-guarded-drawings.json) e [renders iniciais](images/eight-input/consensus-guarded-drawings.jpg). [Resultados na grade](images/eight-input/grid-guarded-drawings.json) e [controles conhecidos](images/eight-input/grid-guarded-split.json) com [renders](images/eight-input/grid-guarded-split.jpg). O parâmetro --consensus em scripts/evaluate_flow_drawings.py reproduz a segunda versão. Quatro testes específicos passaram.

## Visibilidade e identidade da cabeça

O ensaio restringe o movimento a vértices projetados em duas máscaras aceitas de cabeça, com pelo menos uma observação na primeira superfície visível e nenhuma observação visível contrária nas vistas de ajuste. A tolerância de distância é 0,8% da maior dimensão. O deslocamento diminui junto à fronteira da região. As máscaras incluem acessórios e são hipóteses. O baú foi configurado explicitamente sem máscara como controle negativo.

A avaliação reprojeta os vértices selecionados na malha original usando as vistas restantes com máscara aceita. Uma observação visível fora da máscara basta para classificar o vértice como contestado. Sem observação significa ausência de evidência. As contagens dependem da densidade da malha. A janela mede o contorno externo do objeto no recorte da cabeça com margem de 12 px.

| Objeto e vistas de ajuste | Contorno da janela em px | Movidos | Só apoio | Contestados | Sem observação |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pescador, cardinais | 3,601 → 3,590 | 24.263 | 14.609 | 8.405 | 1.249 |
| Pescador, diagonais | 1,876 → 1,875 | 18.107 | 14.452 | 2.925 | 730 |
| Gato, cardinais | 3,664 → 3,662 | 17.732 | 10.018 | 3.924 | 3.790 |
| Gato, diagonais | 2,111 → 2,081 | 10.128 | 8.668 | 1.410 | 50 |
| Capivara, cardinais | 4,289 → 4,204 | 14.408 | 8.412 | 4.895 | 1.101 |
| Capivara, diagonais | 3,171 → 3,155 | 16.033 | 9.270 | 3.992 | 2.771 |

Nenhum vértice fora da seleção de ajuste se moveu e o baú permaneceu intacto nas duas divisões. As vistas reservadas contestaram de 13,9% a 34,6% dos vértices movidos. Isso pode refletir imprecisão da máscara, da câmera ou da correspondência. Não há confirmação de separação anatômica ou correção de olhos duplicados. Ganhos locais abaixo de 2% e ausência de validação semântica impediram a adoção.

![Comparação nas vistas reservadas](images/eight-input/head-guarded-drawings.jpg)

[Resultados por vista](images/eight-input/head-guarded-drawings.json). Reprodução com scripts/evaluate_flow_drawings.py --regional. Cinco testes específicos passaram, incluindo diferenciação entre oclusão, projeção fora da tela e superfície visível.

## Conflitos dentro e fora do objeto

A reprojeção dos vértices selecionados reproduziu as seis populações do ensaio anterior antes da análise. Cada linha soma as duas divisões de vistas. Um vértice pode contar uma vez em cada divisão. Foram usados os pontos originais antes da deformação. As contagens medem desacordo entre projeções, sem estabelecer identidade anatômica.

| Caso | Contestações | Só fora do objeto | Só dentro do objeto e fora da máscara | Ambos |
| --- | ---: | ---: | ---: | ---: |
| Pescador | 11.330 | 4.094 | 6.143 | 1.093 |
| Gato | 5.334 | 4.575 | 738 | 21 |
| Capivara | 8.887 | 7.125 | 1.726 | 36 |

No gato, 86,2% das contestações incluem alguma projeção fora da silhueta. Na capivara são 80,6%. Esses casos exigem investigar o encaixe da forma e da câmera. No pescador, 54,2% só apresentam conflitos internos, com concentração visível no chapéu. A máscara pode omitir acessórios.

A restrição a pontos projetados mais de quatro pixels para dentro da máscara em pelo menos duas vistas de ajuste reduziu a taxa de contestação de 26,74% para 23,93% no pescador, de 19,15% para 17,99% no gato e de 29,19% para 26,20% na capivara. Isso excluiu também 2.916, 4.265 e 1.197 observações apoiadas, respectivamente. A seleção mais estreita não foi adotada. O baú não tem máscara de cabeça neste protocolo.

No mapa, verde indica apoio, azul indica projeção fora do objeto, laranja indica conflito interno até quatro pixels da máscara e vermelho indica conflito interno mais distante. A imagem mostra pontos visíveis por vista. As contagens agrupam as observações por vértice em cada divisão.

![Projeções nas vistas reservadas](images/eight-input/membership.png)

[Contagens e hashes](images/eight-input/membership.json). Reprodução com scripts/audit_region_membership.py.

## Transferência do ajuste de câmera entre regiões

A malha densa permaneceu fixa. Cada câmera anterior recebeu uma correção limitada a 6° de giro horizontal, 5° de inclinação, 6% de escala e 12 px de translação por eixo. A otimização usa IoU a 256 px em uma cópia de 16 mil triângulos. A avaliação usa a malha densa a 512 px. Apenas a correção adicional exclui a parte superior. As câmeras de partida já haviam considerado o objeto inteiro.

A janela superior inclui a máscara aceita da cabeça com margem de 12 px. A faixa inferior começa pelo menos 12 px abaixo da janela e inclui todas as peças visíveis nessa faixa. No baú a separação usa a metade da altura do objeto. Foram avaliadas as 20 vistas com máscara de cabeça aceita e as oito do baú. A tabela apresenta erro médio de contorno em pixels antes e depois.

| Caso | Vistas | Inferior | Superior | Objeto inteiro | Pioras na parte superior |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pescador | 8 | 2,911 → 2,390 | 2,738 → 3,489 | 3,836 → 3,741 | 8 |
| Gato | 5 | 2,836 → 2,667 | 2,732 → 2,962 | 3,767 → 3,679 | 3 |
| Capivara | 7 | 3,161 → 2,967 | 3,810 → 4,175 | 4,501 → 4,520 | 4 |
| Baú | 8 | 2,565 → 2,010 | 1,459 → 2,051 | 3,312 → 3,234 | 7 |

O ajuste reduziu o erro inferior em 27 vistas, mas aumentou o superior em 22. Em oito vistas o objeto inteiro melhorou enquanto a região superior piorou. O ensaio não separa erro da malha, inconsistência do desenho e erro de câmera. A correção global pela faixa inferior foi recusada. As próximas comparações devem verificar cada região protegida antes de selecionar uma câmera.

![Referência, câmera inicial e correção pela faixa inferior](images/eight-input/lower-fit.jpg)

[Parâmetros, recortes e métricas por vista](images/eight-input/lower-fit.json). Reprodução com scripts/audit_lower_camera.py.

## Proteção simultânea de duas regiões

O ensaio ajustou posição, orientação e escala de projeção pela sobreposição das janelas superior, inferior e total. O erro relativo da pior região recebe penalidade adicional. A câmera anterior prevalece quando o contorno ou a IoU piora em qualquer janela, ou quando a redução total não supera 0,05 px. A seleção usa a malha densa em 512 px. Os resultados de contorno são medidos nas próprias vistas de ajuste. Essas janelas são aproximações espaciais das peças.

| Objeto | Ajustes selecionados | Erro médio de contorno em px, incluindo vistas preservadas |
| --- | ---: | ---: |
| Pescador | 2/8 | 3,836 → 3,761 |
| Gato | 3/5 | 3,767 → 3,667 |
| Capivara | 3/7 | 4,501 → 4,404 |
| Baú | 4/8 | 3,312 → 3,035 |

Os pontos faciais ficaram fora da seleção. A avaliação projetou a primeira superfície sob cada anotação frontal para as duas diagonais dianteiras, com tolerância de visibilidade de 0,8% da maior dimensão. Os 18 pares permaneceram visíveis. As identidades são hipóteses anotadas com incerteza de ±2 px. O baú não tem pontos faciais.

Na diagonal direita da capivara o erro do olho passou de 28,35 para 23,36 px e o de uma narina de 26,26 para 21,40 px. A outra diagonal permaneceu igual. No gato cinco de seis erros aumentaram, com variações inferiores a 1,2 px. As câmeras faciais do pescador permaneceram iguais. Uma melhor silhueta não garante alinhamento interno. O ensaio foi recusado para produção.

![Câmeras originais e seleção por região](images/eight-input/balanced.jpg)

[Propostas e erros individuais](images/eight-input/balanced.json). Reprodução com scripts/audit_balanced_camera.py. A execução completa sucedeu após corrigir o tratamento de anotações vazias do baú e a importação de Path na gravação. As malhas permaneceram fixas.

## Projeção frontal dos olhos

![Referência, LOD0 e teste de reprojeção](images/eight-input/eye-owner.png)

O ensaio usa a primeira superfície visível do LOD0 congelado e as câmeras originais. Cada ponto visível na frente recebe a cor frontal em um raio de até 52% da distância entre olhos, com transição a partir de 34%. As anotações assistidas das diagonais servem apenas para centralizar os recortes de avaliação. O baú usa o centro da imagem e não recebe pintura. Trata-se de uma simulação por pixel, sem alteração dos GLBs.

Erro absoluto médio RGB em [0, 1] no recorte de 112 × 72 px comum à referência e à renderização. As colunas mostram o valor atual e o experimental.

| Caso | Frente | 3/4 esquerda | 3/4 direita |
|---|---|---|---|
| Pescador | 0,03883 → 0,03673 | 0,16544 → 0,16480 | 0,20436 → 0,20475 |
| Gato | 0,06742 → 0,05491 | 0,21264 → 0,21270 | 0,18015 → 0,17661 |
| Capivara | 0,04235 → 0,02344 | 0,07777 → 0,08151 | 0,08452 → 0,08937 |
| Baú | 0,00232 → 0,00232 | 0,10456 → 0,10456 | 0,10980 → 0,10980 |

**Decisão experimental** — Projeção recusada. A frente reutiliza a própria imagem de avaliação. Nas diagonais, quatro dos seis erros dos personagens aumentaram. Por inspeção visual, o gato mantém um terceiro arco nas duas diagonais. A capivara apresenta fragmentação junto à marca lateral. O erro RGB isolado não detecta a duplicação de forma confiável. O teste não determina quanto do deslocamento vem da geometria.

Reprodução com `python scripts/audit_eye_owner.py` no ambiente com os modelos e relatórios stage-quality-v4 locais. [Medições por vista](images/eight-input/eye-owner.json).

## Visibilidade compartilhada dos olhos

![Gato antes e depois da remoção das marcas laterais](images/eight-input/eye-ablation.png)

O ensaio localizou componentes escuros horizontais próximos aos pontos assistidos dos perfis. No gato, os 56 e 55 pixels selecionados ficam a pelo menos 10,87% e 9,37% da extensão máxima da malha do respectivo centro frontal projetado. A localização indica onde a marca aparece na superfície. A vista de origem na fusão original permanece desconhecida.

A substituição de 2.038 texels pela mediana de vizinhos da superfície gerou um GLB experimental separado. A releitura confirmou igualdade de vértices, faces e UVs. O pescador, a capivara e o baú não acionaram a regra. O baú não possui pontos faciais anotados.

| Gato | Erro RGB anterior | Após remoção |
|---|---:|---:|
| Frente | 0,06742 | 0,06849 |
| Diagonal esquerda | 0,21264 | 0,21159 |
| Diagonal direita | 0,18015 | 0,17928 |
| Perfil esquerdo | 0,02134 | 0,03102 |
| Perfil direito | 0,02660 | 0,03685 |

A inspeção mostra dois arcos nas diagonais após a remoção e nenhum olho nos perfis. **Correção recusada** por perda de identidade nos perfis.

### Posição comum na superfície

Para cada olho, a busca percorre os pontos visíveis da frente em 512 × 512 e reprojeta no perfil. Aceita o primeiro impacto lateral com tolerância espacial de 0,8% da maior dimensão. A tabela apresenta o menor erro máximo entre as duas projeções em pixels.

| Modelo | Frente e esquerda | Frente e direita |
|---|---:|---:|
| Pescador | 1,52 | 3,28 |
| Gato | 19,10 | 16,04 |
| Capivara | 18,68 | 21,10 |

Somente o primeiro par do pescador atende ao limiar exploratório de 2 px. A amostragem é discreta e os pontos são assistidos. Os resultados dependem da forma, das câmeras, das correspondências e da coerência dos desenhos. O próximo experimento deve separar esses fatores antes de modificar a pintura.

Reprodução com `python scripts/audit_eye_ablation.py` e `python scripts/audit_eye_shared.py` sobre os ativos locais da etapa anterior. [Erros por vista](images/eight-input/eye-ablation.json) e [coordenadas compartilhadas](images/eight-input/eye-shared.json).

## Deformação facial por triangulação

![Referência, LOD0 e deslocamento local](images/eight-input/eye-deform.png)

Com câmeras fixas, cada par frente e perfil define um ponto livre por mínimos quadrados. Os erros máximos desse ajuste foram 2,84 e 2,51 px no gato e 3,38 e 5,95 px na capivara. Os pontos podem ficar dentro da cabeça. Uma deformação gaussiana limitada aproxima a superfície dos pontos livres quando a diferença de erro supera 2 px. A segunda variante reduz o movimento próximo aos quatro contornos cardinais e diminui o passo se alguma normal mudar 90 graus ou mais.

| Erro do centro visível em diagonal reservada | Inicial | Deformação | Com proteção |
|---|---:|---:|---:|
| Gato 3/4 esquerda (+X) | 19,46 | 9,09 | 15,60 |
| Gato 3/4 esquerda (−X) | 18,27 | 4,37 | 18,21 |
| Gato 3/4 direita | 16,98 | 10,08 | 17,00 |
| Capivara 3/4 esquerda | 28,69 | 30,16 | 26,60 |
| Capivara 3/4 direita | 17,67 | 25,69 | 18,44 |

O ensaio mede a projeção do melhor ponto compartilhado após cada ajuste, sem pintura. No gato, o centro +X ficou oculto apenas na diagonal direita. A tabela inclui a correção por raios descrita abaixo. O pescador permaneceu abaixo do limiar de intervenção e o baú não possui pontos faciais. As duas malhas de controle permaneceram iguais.

**Decisão** — Ambas as variantes foram recusadas. A primeira piorou o contorno em sete das oito vistas do gato e uma normal da capivara mudou mais de 90 graus. A proteção evitou essa mudança, mas o ganho ficou concentrado na diagonal esquerda.

[Renderização protegida](images/eight-input/eye-protected.png) · [Dados iniciais e deformação](images/eight-input/eye-deform.json) · [Dados com proteção](images/eight-input/eye-protected.json). Reprodução com `python scripts/audit_eye_deform.py` e o mesmo comando com `--protect`.

## Visibilidade por raios

![Centros candidatos nas diagonais. Verde indica visibilidade e vermelho indica oclusão](images/eight-input/eye-rays.png)

A validação das diagonais passou a lançar um raio da câmera ao centro candidato e buscar o primeiro triângulo em ambas as orientações. A tolerância de profundidade corresponde a 0,01% da maior dimensão. A busca inicial frente e perfil ainda usa pixels.

O controle usa os 320 centros de faces de uma icosfera convexa em oito câmeras. A orientação de cada face em relação à câmera fornece a classificação independente. Entre 2.560 observações, 894 eram visíveis. A leitura do pixel mais próximo perdeu 80 delas (8,95%) e não registrou falsos visíveis. Os raios acertaram todas as classificações nesse controle.

Na malha do gato, o teste por pixel omitiu o centro −X na diagonal esquerda. O centro +X na direita permanece encoberto por uma superfície 1,71% da maior dimensão à frente. A anotação da referência inclui os dois olhos em ambas as diagonais. Os pontos representam centros geométricos candidatos. A visibilidade do traço inteiro ainda requer avaliação. Os resultados do pescador e da capivara coincidiram nos dois métodos. O baú foi excluído por ausência de olhos.

Reprodução com `python scripts/audit_eye_rays.py` após o ensaio de posição compartilhada. [Classificação e profundidade de cada ponto](images/eight-input/eye-rays.json).

## Seleção inicial por raios

A variante `--rays` de `scripts/audit_eye_deform.py` ordena as amostras da frente pelo maior erro entre as duas projeções e verifica a linha de visão em ambas as câmeras. As diagonais continuam reservadas. Dois dos seis centros iniciais mudaram de pixel. No pescador, o erro do par frontal e direito passou de 3,28 para 2,75 px. No gato, o erro do par frontal e esquerdo permaneceu próximo de 19,11 px. A capivara manteve a regressão nas diagonais após a deformação. O baú continuou sem intervenção. A mudança de seleção não justifica adotar a deformação.

[Resultados com raios](images/eight-input/eye-deform-rays.json) · [Renderização](images/eight-input/eye-deform-rays.png) · [Variante protegida](images/eight-input/eye-protected-rays.json) · [Renderização protegida](images/eight-input/eye-protected-rays.png)

## Transferência pelo centro do texel

O ensaio conserva as malhas, as coordenadas UV, as câmeras e a pintura do mestre do experimento E03. Para cada LOD, duas transferências usam as mesmas cores de reserva do GLB anterior nas regiões sem correspondência. A amostragem bilinear anterior interpolava entre o primeiro e o último centro da textura. A nova convenção situa o primeiro centro a meio texel da borda e limita a leitura aos extremos do atlas.

Redução relativa do erro absoluto médio RGB contra a renderização do mestre, calculada sobre a média das oito vistas em cada nível. A área avaliada exclui dois pixels na borda da interseção das máscaras. Todos os 96 pares melhoraram nessa métrica.

| Comparação visual | LOD0 · 1024 | LOD1 · 512 | LOD2 · 256 |
|---|---:|---:|---:|
| [Pescador](images/atlas-centers/fisher.jpg) | 35,31% | 12,40% | 1,43% |
| [Gato](images/atlas-centers/cat.jpg) | 22,50% | 8,71% | 1,75% |
| [Capivara](images/atlas-centers/capy.jpg) | 23,17% | 7,14% | 1,15% |
| [Baú](images/atlas-centers/chest.jpg) | 41,03% | 19,02% | 3,07% |

No baú, o erro nas quatro diagonais do LOD0 passou de 0,00389 para 0,00226. A diferença visual é sutil. A transferência também reproduz falhas presentes no mestre. Contra o desenho original, houve variação nos dois sentidos, com piora máxima relativa de 0,66% em uma vista. O critério de ganho de 10% frente ao desenho para substituir a projeção por LOD permanece em aberto.

**Decisão** — Adotar o centro do texel no módulo experimental de transferência. Manter a pintura atual do gerador. Reprodução com `python scripts/audit_atlas_centers.py` sobre os GLBs locais de `master-atlas-v1`. [Medições, cobertura e hashes](images/atlas-centers/results.json).

## Emendas no mestre por vizinhança UV

![Recortes ampliados do mestre](images/master-seams/details.png)

O teste reconstrói duas pinturas nas mesmas coordenadas UV dos mestres E03. Quatro vistas cardinais fornecem as cores. A primeira variante escolhe a projeção de maior peso por texel. A segunda penaliza mudanças de origem com salto de cor entre vizinhos próximos em 3D e com normais compatíveis. Cada texel conserva uma única amostra. A regra não cruza as ilhas separadas no atlas e não identifica partes semanticamente.

A contagem considera cada par horizontal e vertical uma vez, com diferença média absoluta RGB superior a 0,18 na troca de vista. O contador preliminar repetia o eixo horizontal. Os valores abaixo vêm da reexecução corrigida. Os recortes de 48 × 48 px mostram a região com maior mudança média entre variantes nas diagonais reservadas. A ampliação é de 4×. As comparações completas estão nos links da tabela.

| Modelo | Texels alterados | Transições fortes | Variação do erro RGB nas diagonais | Variação do erro de gradiente |
|---|---:|---:|---:|---:|
| [Pescador](images/master-seams/fisher.jpg) | 197 | 1.539 → 1.397 | +0,0182% | +0,0111% |
| [Gato](images/master-seams/cat.jpg) | 219 | 1.454 → 1.212 | −0,0011% | −0,0731% |
| [Capivara](images/master-seams/capy.jpg) | 91 | 1.088 → 981 | −0,0016% | −0,0349% |
| [Baú](images/master-seams/chest.jpg) | 8 | 151 → 145 | +0,0003% | −0,0003% |

A variação compara as médias das quatro diagonais de cada modelo contra o desenho. O erro de gradiente mede a diferença absoluta das magnitudes Sobel da intensidade média. Uma transição forte também pode ser parte legítima de uma estampa. A redução desse indicador não garante ganho visual. No farol do gato persistem marcas escuras e no pescador a aba do chapéu invade a região da face. Somente cinco das 16 diagonais reduziram o erro RGB. **Variante recusada** para uso no gerador.

Reprodução com `python scripts/audit_master_seams.py` sobre os mestres E03 locais. [Dados por vista e localização dos recortes](images/master-seams/results.json).

## Registro da referência antes da pintura

![Referência, pintura básica e registro dos contornos](images/master-registration/details.png)

O ensaio mantém as câmeras, a geometria e as UVs do mestre E03. As distâncias assinadas aos contornos das quatro vistas cardinais orientam o deslocamento das coordenadas de leitura da imagem. O ajuste limita o movimento a 10 px, exige redução da divergência das máscaras e verifica o determinante local da transformação. A visibilidade continua sendo medida nas coordenadas originais. Uma segunda variante usa o registro somente em texels sem cor observada.

A coluna de máscaras mede a redução dos pixels divergentes nas quatro entradas. As duas colunas RGB medem a variação relativa do erro médio contra as quatro diagonais reservadas. Valores negativos indicam melhoria do erro RGB.

| Modelo | Redução da divergência de máscaras | RGB com registro | RGB só em lacunas | Texels recuperados |
|---|---:|---:|---:|---:|
| [Pescador](images/master-registration/fisher.jpg) | 53,98% | −2,000% | −1,750% | 9.863 |
| [Gato](images/master-registration/cat.jpg) | 42,58% | −0,390% | −0,065% | 1.169 |
| [Capivara](images/master-registration/capy.jpg) | 47,68% | −0,359% | −0,249% | 1.685 |
| [Baú](images/master-registration/chest.jpg) | 81,15% | +0,190% | +0,329% | 9.469 |

![Referência, pintura básica e preenchimento de lacunas](images/master-fill/details.png)

Em cada linha, o recorte ampliado corresponde à maior mudança média em uma janela de 48 × 48 px entre as diagonais. As áreas marrons uniformes incluem a cor de reserva do experimento. O registro completo reduziu o erro RGB em 13 de 16 diagonais. A variante restrita melhorou 12 de 16, mas elevou o erro médio de gradiente em três modelos. Na traseira do baú, uma faixa vertical ocupa uma região de madeira contínua na referência. **Ambas as variantes permanecem experimentais**. A concordância de silhuetas não garante correspondência dos detalhes internos.

Reprodução com `python scripts/audit_master_seams.py --register` e `python scripts/audit_master_seams.py --fill`. [Medições do registro](images/master-registration/results.json) e [medições das lacunas](images/master-fill/results.json).

## Continuidade da superfície e vistas adicionais

![Referência, pintura por quatro vistas e propagação pela superfície](images/master-geodesic/details.png)

A primeira estratégia propaga cor entre triângulos que compartilham uma aresta após a união de vértices com posição idêntica. A distância máxima ponderada é 3,5% da maior dimensão. Mudanças bruscas de normal e identificadores de peça diferentes interrompem a propagação. Os identificadores só atuam quando disponíveis. Peças fundidas sem essa informação ainda podem trocar cor. A execução verificou que as amostras originalmente observadas permaneceram idênticas.

A segunda estratégia oculta amostras junto às lacunas e exige que a estimativa na face de origem supere a cor de reserva por mais de 0,04 em erro RGB médio. A terceira usa as quatro vistas cardinais e três diagonais para completar lacunas. A diagonal avaliada fica fora da pintura a cada rodada. Os quatro resultados dessa terceira estratégia vêm de quatro pinturas distintas por objeto. As câmeras continuam sendo as do estudo E03.

Variação relativa do erro RGB médio contra os desenhos nas quatro diagonais, em comparação com a pintura básica de quatro vistas de cada execução. Valores negativos indicam melhora. A diferença absoluta máxima entre as métricas de base das execuções foi inferior a 0,0000024 após uniformizar a rasterização.

| Modelo | Lacunas preenchidas pela superfície | Superfície | Com validação local | Sete vistas |
|---|---:|---:|---:|---:|
| [Pescador](images/master-seven/fisher.jpg) | 32.503 / 44.280 | −2,044% | −2,044% | −0,659% |
| [Gato](images/master-seven/cat.jpg) | 16.775 / 40.113 | −0,602% | −0,155% | −0,069% |
| [Capivara](images/master-seven/capy.jpg) | 17.563 / 44.628 | −0,425% | −0,143% | −0,062% |
| [Baú](images/master-seven/chest.jpg) | 21.658 / 64.545 | +0,903% | +0,259% | +1,376% |

O preenchimento por superfície atingiu 88.499 texels. A validação local reduziu a cobertura para 42.584 e deixou manchas nos recortes. No baú, as sete vistas elevaram o erro de gradiente em 15,16% e pioraram o erro RGB nas quatro diagonais. **As três variantes foram recusadas para produção**. A cobertura adicional não garante correspondência correta de materiais.

Reprodução local com `python scripts/audit_master_seams.py --geodesic`, `python scripts/audit_master_seams.py --guarded` e `python scripts/audit_master_seven.py`. [Recortes com validação](images/master-guarded/details.png) e medições por [superfície](images/master-geodesic/results.json), [validação local](images/master-guarded/results.json) e [sete vistas](images/master-seven/results.json).

## Controle de pintura com câmeras conhecidas

Cada mestre E03 foi renderizado em oito posições com a mesma órbita de câmera. A pintura recebeu somente as quatro vistas cardinais. O ensaio compara a leitura anterior, a amostragem pelo centro do pixel e a combinação desta com preenchimento pela superfície. As diagonais servem de avaliação. As medidas abaixo são reduções relativas do erro RGB médio nas quatro diagonais em relação à leitura anterior. Valores negativos indicam regressão.

| Modelo | Centro na textura E03 | Centro no padrão 3D | Centro e preenchimento no padrão 3D | Centro na prancha desenhada |
|---|---:|---:|---:|---:|
| [Pescador](images/known-pattern/fisher.jpg) | 11,30% | 7,25% | 24,29% | 0,08% |
| [Gato](images/known-pattern/cat.jpg) | 11,19% | 6,08% | 22,49% | −0,16% |
| [Capivara](images/known-pattern/capy.jpg) | 9,50% | 5,34% | 22,54% | −0,12% |
| [Baú](images/known-pattern/chest.jpg) | 9,31% | 4,97% | 17,47% | 0,04% |

A textura E03 preserva o marrom usado como reserva em áreas sem cobertura. Recuperar exatamente essa cor favorece a manutenção de lacunas. O segundo controle atribui uma cor a cada posição da superfície por função trigonométrica e inclui faixas escuras. A cor esperada independe das vistas e do preenchimento anterior, embora as malhas continuem sendo as mesmas.

Nos texels observados pelas duas convenções, o centro do pixel reduziu o erro de 6,22% a 7,35% no padrão 3D. Entre os texels efetivamente preenchidos, a propagação reduziu o erro de 70,38% a 74,59% contra a reserva. Ao incluir as lacunas ainda sem estimativa, a redução ficou entre 11,29% e 54,47%. Esses ganhos dependem do padrão sintético.

**Decisão** — O centro do pixel melhorou 32 de 32 diagonais nos dois controles e 7 de 16 nas pranchas desenhadas. O ajuste permanece opcional para pesquisa. Os desenhos possuem geometria e calibração aproximadas, além de possíveis variações de identidade. O ensaio não isola a contribuição de cada fator.

Reprodução com `python scripts/audit_known_paint.py`, o mesmo comando com `--pattern` e `python scripts/audit_master_seams.py --centers`. [Dados E03](images/known-paint/results.json), [padrão 3D](images/known-pattern/results.json), [pranchas](images/master-centers/results.json) e [recortes das pranchas](images/master-centers/details.png).

## Identidade e visibilidade das marcações faciais

A auditoria com câmera fixa combina o ajuste frontal e lateral com a primeira superfície interceptada pelo raio na malha LOD0. Cada uma das dez correspondências dos três personagens tem duas projeções diagonais possíveis. O baú permanece como controle sem marcações faciais.

| Classificação exclusiva | Projeções |
| --- | ---: |
| Sem anotação | 2 |
| Identidade bilateral ambígua | 2 |
| Oculta pela superfície | 1 |
| Erro acima de 2 px no ajuste inicial | 13 |
| Erro acima de 2 px apenas na diagonal | 1 |
| Dentro da tolerância | 1 |

Na capivara, as coordenadas horizontais das narinas passam de 248 e 269 na frente para 311 e 296 na diagonal direita. A inversão exige revisão da identidade dos pontos. A única projeção aceita pertence ao pescador e ainda exige confirmação semântica. As anotações foram preservadas. A deformação automática da cabeça foi recusada por falta de suporte entre vistas. A auditoria não separa sozinha os efeitos de câmera, desenho e geometria.

![Marcações originais conferidas nas vistas](images/identity-review/annotations.png)

[Relatório por ponto](images/identity-review/report.json) · [Código da auditoria](../scripts/audit_landmark_identity.py)
