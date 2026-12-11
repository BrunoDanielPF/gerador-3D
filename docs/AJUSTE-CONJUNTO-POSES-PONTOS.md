# Ajuste conjunto de poses e pontos

**Execução:** 11/12/2026 · **Controles:** pescador, gato, capivara e baú · **Resultado:** doze variantes principais recusadas; fluxo padrão preservado.

## Hipótese e protocolo

O experimento testa se ajustes limitados dos ângulos laterais, estimados junto aos pontos 3D de olhos e focinho, melhoram a previsão nas oblíquas. Difere do [registro anterior no plano da imagem](CORRESPONDENCIAS-SEMANTICAS.md) e da [calibração histórica](CALIBRACAO-CRUZADA.md): altera ângulos físicos limitados e propaga suas correções, sem ajustar cada oblíqua.

As mesmas 40 observações assistidas e dez identidades foram mantidas, com incerteza declarada de ±2 px. Não constituem verdade anatômica independente. O baú permanece sem hipótese facial.

O ajuste recebe somente pontos da frente e laterais; sua interface rejeita observações e contornos de oblíquas. A câmera frontal fixa a referência, mantendo posição, alvo, distância e focal. Nas laterais, yaw/pitch variam até ±8°/±6°, sem parâmetros adicionais de focal, translação de imagem ou roll. Os pontos partem da triangulação inicial e variam até 20% da extensão da cabeça por coordenada, com regularização explícita.

Cada oblíqua recebe metade da correção da lateral correspondente; frente e traseira ficam fixas. Essa interpolação é uma hipótese predefinida, não uma pose intermediária estimada. Pontos reservados não escolhem correspondências, parâmetros ou centro da órbita.

**Limite da reserva:** pontos e silhuetas das oblíquas não entram neste novo ajuste, mas as câmeras base E00 já haviam sido preparadas com as imagens dos objetos. Não se trata de um conjunto de imagens completamente independente.

## Variantes e restrições

| Variante | Centro da órbita | Restrições de imagem |
| --- | --- | --- |
| Cena / pontos | Alvo original de cada câmera | Pontos cardinais |
| Cena / contorno | Alvo original de cada câmera | Pontos e contornos cardinais |
| Cabeça / pontos | Centro compartilhado da região superior conectada | Pontos cardinais |
| Cabeça / contorno | Centro compartilhado da região superior conectada | Pontos e contornos cardinais |

A órbita da cabeça transforma posição e alvo da câmera em torno do centro regional, mantendo sua projeção central. Isso separa a orientação do deslocamento causado pela órbita em torno do corpo.

O termo de contorno usa até 96 amostras 3D da borda visível por cardinal, excluindo a fronteira inferior do pescoço. As amostras anteriores ao ajuste são comparadas ao campo de distância da máscara. A fronteira interna tem distância zero, reutilizando o cálculo corrigido do projeto para evitar incentivo artificial ao encolhimento. Trata-se de aproximação unilateral: mudanças de oclusão exigem avaliação posterior com novas renderizações.

O ajuste robusto contém priors de ângulo e deslocamento. O Jacobiano dos dados pontuais é avaliado separadamente da regularização. Posto completo local não comprova unicidade global, anatomia ou estabilidade.

## Resultados reservados

Erro mediano euclidiano nas duas oblíquas, em referências de 512 px, com seis observações por personagem:

| Controle | Câmeras fixas | Cena / pontos | Cena / contorno | Cabeça / pontos | Cabeça / contorno |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pescador | 7,215 | 7,845 | 7,724 | 6,738 | 6,694 |
| Gato | 9,409 | 9,724 | 9,630 | 11,923 | 11,724 |
| Capivara | 17,670 | 21,002 | 21,045 | 21,001 | 21,001 |
| Baú | Não aplicável | Não executado | Não executado | Não executado | Não executado |

O ganho de aproximadamente 7,2% do pescador na variante cabeça/contorno não atingiu o mínimo de 20% e apresentou regressões de contorno. A mesma variante piorou gato e capivara. Nenhuma das doze variantes passou no conjunto de critérios.

O RMS **por coordenada de treinamento** caiu de 1,481 para 1,150 px no pescador, 3,145 para 2,691 px no gato e 4,993 para 4,130 px na capivara nessa variante. É uma medida diferente da mediana euclidiana reservada. A redução do resíduo de ajuste não se transferiu consistentemente às vistas reservadas.

## Sensibilidade e superfície

Quatro perturbações determinísticas de ±2 px foram aplicadas ao treinamento de cada variante. Suas previsões foram comparadas às previsões originais nas câmeras reservadas, sem utilizar as localizações observadas dessas vistas no novo ajuste. São testes de estresse locais, não intervalos estatísticos de confiança.

A órbita da cabeça no gato apresentou deriva superior a 10 px em um cenário. Na capivara, variantes centradas na cabeça atingiram os limites de yaw/pitch dos dois lados. Isso demonstra restrições ativas, sem provar que ampliar limites produziria uma solução correta.

Os dados pontuais apresentaram posto local completo: 13 parâmetros no pescador/gato e 16 na capivara. Nenhuma variante sustentou todos os pontos a até 2% da extensão regional da superfície e visíveis nas oblíquas. A verificação usa profundidade e a normal da face mais próxima; não detecta semanticamente o relevo de olhos ou nariz.

O filtro exige redução de 20% da mediana reservada, erro máximo de 6 px, nenhuma observação piorando mais de 2 px, perda de IoU até 0,005 e aumento do erro de contorno até 5% nas silhuetas globais e janelas da cabeça. Exige também deriva até 4 px nos testes de estresse, suporte visível da superfície, convergência e posto local completo.

Convergência não equivale a aprovação: `fit.accepted` registra o sucesso numérico; `decision.accepted` verifica o conjunto de critérios e foi falso em todas as variantes.

## Comparações reais

As imagens mostram **a mesma geometria densa em projeções diferentes**. Não houve inferência neural nova, deformação ou alteração de textura. O recorte quadrado por linha abrange a união das extensões da cabeça entre todas as variantes e a máscara de referência.

![Pescador: câmeras fixas e dois ajustes recusados](images/joint-pose-points/fisher-mobile.webp)

![Pescador: órbita centrada na cabeça](images/joint-pose-points/fisher-head.webp)

![Gato: regressão nas vistas reservadas](images/joint-pose-points/cat-head.webp)

![Capivara: proporções incorretas persistem](images/joint-pose-points/capy-head.webp)

![Baú: controle sem ajuste facial](images/joint-pose-points/chest-comparison.webp)

Comparações da órbita da cena: [pescador](images/joint-pose-points/fisher-scene.webp), [gato](images/joint-pose-points/cat-scene.webp) e [capivara](images/joint-pose-points/capy-scene.webp). Pontos observados e previstos sobre entradas: [pescador](images/joint-pose-points/fisher-points.webp), [gato](images/joint-pose-points/cat-points.webp) e [capivara](images/joint-pose-points/capy-points.webp).

## Decisão experimental

O ajuste angular conjunto não foi adotado. A instrumentação mede relações entre ângulos, pontos, incerteza e silhueta, mas não solucionou o focinho ou a fidelidade de forma. O resultado não descarta outras calibrações: interpolação angular, priors e geometria aproximada são limites deste protocolo.

**Próxima prioridade:** comparar perfis de reconstrução e, quando viável, outra arquitetura, mantendo os mesmos recortes regionais, observações e controles. A comparação deve avaliar forma antes da pintura, memória/tempo e estabilidade entre personagens. Um perfil diferente do mesmo motor deve ser identificado como perfil, não como modelo fundacional independente. Ampliar os graus de liberdade da calibração não é uma melhoria demonstrada.

Aparência no mestre, correção dos LODs menores do gato e animação permanecem frentes distintas. As câmeras de produção, mestres, LODs, materiais e fluxo padrão foram preservados.

## Reprodução e validação

```powershell
./.venv/Scripts/python.exe scripts/experiment_joint_calibration.py --output data/experiments/NOVO-AJUSTE-POSES-PONTOS
./.venv/Scripts/python.exe scripts/publish_joint_pose_points.py --experiment data/experiments/NOVO-AJUSTE-POSES-PONTOS
```

Requer quatro controles locais E00, máscaras de componentes, anotações e relatórios de extração regional. A execução final `joint-pose-points-v4` contém doze ajustes principais e 48 ajustes de estresse, além dos controles fixos. Versões anteriores foram ensaios de desenvolvimento.

[Relatórios, câmeras derivadas, métricas e hashes](experimentos/joint-pose-points-2026-12-11.json) · [Procedência das onze imagens](images/joint-pose-points/sources.json).

**Validação:** 292 testes Python e 30 JavaScript aprovados. Os novos testes cobrem referência frontal fixa, propagação angular, centro da órbita, independência das câmeras reservadas, rejeição de observações/contornos reservados no ajuste e limites dos parâmetros. O módulo histórico e seus testes foram preservados. A única advertência Python é de depreciação de uma dependência Starlette.
