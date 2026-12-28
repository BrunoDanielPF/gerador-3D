# Qualidade da malha e da pintura no pacote Godot

## Continuidade da pintura

A opção experimental **Corrigir emendas de textura no corpo** atua nas bordas que representam a mesma aresta da superfície em duas ilhas UV. A comparação usa as duas faces adjacentes. A região superior de 40% da altura, dobras com produto escalar de normais até 0,90 e amostras com diferença superior a 32 em algum canal ficam fora da correção. Essa faixa de altura é uma heurística e pode excluir acessórios ou incluir parte de um rosto em poses incomuns.

A correção altera até 12 unidades por canal em uma escala de 0 a 255. A escolha da intensidade exige queda da diferença média de cor sem aumento do percentil 95, nem piora média em cada faixa tratada. A conferência em oito vistas compara a nova textura com a anterior na mesma geometria. Mantém a textura de entrada se as evidências forem insuficientes ou se os limites de pintura forem excedidos.

### Comparação isolada nas malhas exportadas

Diferença média absoluta entre os lados das emendas em quatro posições de cada aresta, distintas das usadas no ajuste e na seleção. Valores menores indicam maior continuidade. Os arquivos foram reabertos após gravação.

| Modelo | Principal | LOD 1 | LOD 2 |
|---|---:|---:|---:|
| Gato | 7,738 → 6,633 | 7,704 → 6,773 | 7,919 → 7,224 |
| Capivara | 9,553 → 8,476 | 8,331 → 7,424 | 8,075 → 7,501 |
| Pescador | 3,479 → 2,392 | 4,439 → 3,342 | 5,163 → 4,641 |
| Baú | 1,783 → 1,057 | 1,816 → 1,292 | 2,074 → 1,497 |

A média melhorou nas 12 malhas. O percentil 95 ficou praticamente igual nos veículos. A rotina preserva transições de alto contraste que podem representar estampas, mudanças de material ou falhas de projeção. Não corrige a posição de desenhos duplicados dentro de uma ilha UV.

## Do mestre ao pacote

A reexportação reutiliza os mestres e observações locais, mantendo os mesmos arquivos de referência para comparar as etapas. O processo inclui projeção regional, nitidez adaptativa, ajuste por partes, correção de emendas e preparação das animações. A comparação usa os GLBs contidos no ZIP. O enquadramento do mestre permanece fixo para as três malhas de jogo em cada vista. As referências recebem um recorte independente. Diferenças de perspectiva entre a ilustração e a câmera também afetam as medidas.

![Referências, mestres e dois níveis de detalhe das malhas texturizadas](images/qualidade-pacote.png)

Médias de oito vistas por modelo. A sobreposição (IoU) mede a interseção das silhuetas dividida pela união. O erro de cor é a diferença absoluta média dos canais RGB de 0 a 255 na área interna comum à referência e aos três níveis.

| Modelo | Mestre × referência | Principal × mestre | LOD 2 × mestre | Erro RGB principal | Erro RGB LOD 2 |
|---|---:|---:|---:|---:|---:|
| Pescador | 72,81% | 99,72% | 99,08% | 30,41 | 30,42 |
| Baú | 83,26% | 99,96% | 99,84% | 18,75 | 18,79 |
| Gato | 88,19% | 99,75% | 99,21% | 51,05 | 51,13 |
| Capivara | 88,62% | 98,05% | 97,56% | 41,13 | 41,09 |

O maior desvio de silhueta aparece entre a referência e o mestre. A vara do pescador cruza o chapéu em uma posição diferente, e a diagonal do baú mostra lados opostos na referência e na renderização. A orientação da câmera e a consistência da prancha precisam ser verificadas antes de atribuir esses desvios à geometria. Permanecem desalinhamentos no para-brisa do gato e no estepe da capivara.

Os 12 níveis aceitaram a correção de emendas na reexportação. A auditoria conferiu o atlas incorporado em cada GLB estático contra a textura PNG correspondente no ZIP. O Godot 4.7.1 abriu os 12 clipes diretamente dos pacotes, verificando 33 poses de cada um, pivôs locais, movimento dos ossos esperados e retorno ao repouso. O baú articula a tampa, os veículos giram as rodas e o pescador movimenta a cabeça e os membros. A conferência não mede interpenetração de peças nem inclui o giro experimental da cabeça dos animais.

## Orientação e enquadramento

![Referências e renderizações do mesmo mestre com três câmeras](images/diagonais.png)

A opção experimental **Conferir diagonais e ajustar a pintura** usa a malha principal para comparar duas projeções, cinco ângulos horizontais dentro de ±15° e quatro elevações. A busca usa renderizações a 192 px e reavalia as alternativas a 448 px. A ordem das referências permanece inalterada. O aviso de possível inversão exige melhora de cor e concordância de contorno nos dois lados do mesmo par. O baú gerou esse aviso nas diagonais da frente.

A tabela mede a média da sobreposição de silhuetas nas quatro diagonais do mestre fixo a 576 px, com recortes normalizados a 384 px. A coluna de ângulo estimado inclui todas as hipóteses diretas, mesmo quando a pintura foi rejeitada. A última coluna testa a hipótese de inversão. As referências usadas para a busca também entram na medição. Os resultados descrevem o efeito da câmera nos quatro controles conhecidos.

| Modelo | Padrão | Ângulo estimado | Lado oposto |
|---|---:|---:|---:|
| Baú | 77,06% | 86,60% | 90,59% |
| Pescador | 70,32% | 74,98% | 63,06% |
| Gato | 85,20% | 89,96% | 81,46% |
| Capivara | 84,95% | 90,79% | 80,20% |

O ajuste de pintura requer ganho de pelo menos um ponto percentual de sobreposição na malha principal, sem aumento de erro de cor na vista. A etapa fica suspensa quando a ordem é suspeita. Cada nível testa três correções que preservam as bordas UV e a área frontal observada. A opção escolhida precisa reduzir o erro médio RGB em mais de 0,05 nas duas configurações de câmera e respeitar os limites de contorno, contraste e rosto nas oito vistas.

Nos GLBs estáticos reabertos dos pacotes, a redução média do erro RGB nas câmeras originais foi de 0,356, 0,354 e 0,838 nos três níveis do gato e 0,268 no LOD 2 do pescador, na escala de 0 a 255. Os demais oito níveis mantiveram as texturas. O Godot abriu as 12 malhas estáticas com textura. A medição não inclui nova inferência nem revalidação dos clipes com essa opção.

## Reprodução

A rotina usa os arquivos locais dos estudos anteriores, incluindo o projeto Godot de validação. A execução de `replay_paint.py` gera novos modelos locais sem substituir os controles de projeção.

```powershell
.venv\Scripts\python.exe scripts/check_paint_guard.py
.venv\Scripts\python.exe scripts/check_body_seams.py
.venv\Scripts\python.exe scripts/replay_paint.py --body-seams
.venv\Scripts\python.exe scripts/audit_package_quality.py
.venv\Scripts\python.exe scripts/check_diagonal_views.py
.venv\Scripts\python.exe scripts/report_diagonal_views.py
godot_console --headless --path data/experiments/parts-finish-v1 --script (Resolve-Path scripts/check_paint_guard.gd).Path -- (Resolve-Path data/experiments/diagonal-views).Path
godot_console --headless --path data/experiments/parts-finish-v1 --script (Resolve-Path scripts/check_package_motion.gd).Path -- (Resolve-Path data/experiments/body-seams-replay).Path chest cat capy fisher
```

Os relatórios por vista ficam em `data/experiments/body-seams-replay`. A execução não refaz a inferência neural. Os quatro controles conhecidos permanecem fora da validação independente.
