# Validação reservada da lanterna

O [protocolo](images/lantern/protocol.json) foi congelado no commit `6e37de3` antes da inferência. A lanterna é uma composição procedural inédita com alça, quatro hastes e botão assimétrico. A [prancha de oito vistas](images/lantern/sheet.png) vem da mesma geometria. O teste avalia transferência para outra forma em condições controladas. A origem usa primitivas sobrepostas e não representa uma ilustração independente.

![Referência e duas pinturas no LOD0](images/lantern/mobile.png)

## Reconstrução

O Hunyuan3D-2mv Turbo recebeu quatro vistas cardinais com semente 12345, oito passos e resolução 256. A saída nativa tem 328.828 triângulos, sem redução nem remoção de fragmentos. A inferência durou 114,44 s e o pico de alocação do PyTorch foi 2.514 MiB. O ajuste de escala e orientação usou os limites da origem e as silhuetas cardinais. As quatro diagonais ficaram reservadas.

Nas diagonais, a interseção sobre união das silhuetas variou de 92,00% a 92,47%. A distância média entre as primeiras superfícies visíveis correspondeu a 1,53% da maior dimensão da origem, sobre a interseção das máscaras com erosão de dois pixels. A medida exclui a área sem sobreposição. [Inferência e enquadramento](images/lantern/shape.json) · [Profundidade por vista](images/lantern/surface.json)

## Pintura e decisão

O candidato utiliza leitura pelo centro do pixel, preenchimento pela malha de 20.564 texels do mestre e transferência a três níveis. A comparação usa projeção direta por nível e as mesmas superfícies. A transferência emprega a projeção direta como reserva nos pontos rejeitados. A [prancha completa](images/lantern/comparison.jpg) inclui a pintura do mestre.

| Nível | Triângulos | Erro RGB direto | Erro transferido | Redução média | Arestas com mais de duas faces |
|---|---:|---:|---:|---:|---:|
| LOD0 | 24.000 | 0,03583 | 0,03448 | 3,77% | 0 |
| LOD1 | 12.000 | 0,03590 | 0,03489 | 2,82% | 0 |
| LOD2 | 6.000 | 0,03788 | 0,03659 | 3,39% | 3 |

O erro caiu nas 12 comparações. A alça e o botão continuam reconhecíveis. A transferência reduziu faixas marrons na área amarela e deixou pontos dispersos. A forma do botão e as ligações da alça ainda divergem da referência. **Candidato recusado** pelo ganho inferior aos 10% exigidos no LOD0 e pela falha de fechamento no LOD2. [Métricas e cobertura](images/lantern/paint.json)

O Godot 4.7.1 importou e instanciou os sete GLBs originais do ensaio, com contagens de triângulos e materiais texturizados verificadas. O teste sem interface não mede desempenho ou fidelidade visual em dispositivos móveis e navegadores. [Relatório do Godot](images/lantern/godot.json)

## Diagnóstico posterior ao congelamento

A redução com agressividade 5 em vez de 7 fechou o LOD2 da lanterna com o mesmo orçamento. O [GLB reexportado](images/lantern/retry.json) passou na [segunda verificação no Godot](images/lantern/retry-godot.json). A comparação em cinco mestres fechados mostrou apenas 7 de 15 níveis fechados com a mudança, ante 3 de 15. O diagnóstico posterior não altera a decisão reservada. A lanterna passa a integrar o conjunto de desenvolvimento.

### Controle do exportador

A falha de três arestas pertence à redução quadrática bruta do protocolo reservado. O [redutor atual com validação de sólido](images/lantern/production.json) entregou 15 de 15 malhas fechadas nos cinco mestres e manteve a contagem de componentes em 10 de 15. A [redução com preservação explícita de topologia](images/lantern/preserve.json) fechou 15 de 15, manteve a contagem em 15 de 15 e apresentou desvio volumétrico máximo de 0,279%, ante 0,417% no redutor atual. Contagens iguais não comprovam identidade geométrica. Estes dois controles verificam a geometria antes da pintura e não foram os GLBs da prova reservada no Godot. A opção alternativa permanece em avaliação.

## Reprodução

No ambiente local com os pesos, dependências e Godot disponíveis, o protocolo usa um diretório novo em `data/experiments/lantern-v1`. O congelamento recusa diretórios existentes. Os controles posteriores também requerem os quatro mestres locais do estudo.

```powershell
.venv\Scripts\python.exe scripts/benchmark_lantern.py freeze
.venv\Scripts\python.exe scripts/benchmark_lantern.py infer
.venv\Scripts\python.exe scripts/benchmark_lantern.py evaluate
.venv\Scripts\python.exe scripts/benchmark_lantern.py godot
.venv\Scripts\python.exe scripts/lantern_surface.py
.venv\Scripts\python.exe scripts/lantern_topology.py
.venv\Scripts\python.exe scripts/compare_production_levels.py
.venv\Scripts\python.exe scripts/compare_closed_levels.py
```
