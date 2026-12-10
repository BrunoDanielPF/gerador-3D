# Correspondências entre vistas e pequenas lacunas de pintura

Registro de 10 de dezembro de 2026. Este ciclo separa calibração de câmera
de preenchimento de cor. Nenhuma hipótese recusada substitui o controle.
Baú, pescador e capivara são casos de desenvolvimento/regressão já utilizados;
não são novos testes independentes.

## Alinhamento: correspondências nas imagens originais

`app/view_tracks.py` extrai traços locais por SIFT, exige correspondência
recíproca e um ciclo fechado em três imagens originais. Marcas a menos de
12 px são deduplicadas para evitar contar diferentes orientações do mesmo
traço como evidências independentes. Não usa a textura gerada para criar
correspondências. Os traços são hipóteses de aparência, sem identidade
semântica garantida: desenhos repetidos ainda podem produzir associações falsas.

O protocolo exige quatro traços distintos com extensão espacial de pelo
menos 10% do quadro em cada vista. Permite dois grupos com pelo menos dois
traços para ajuste e dois para validação. Ambos precisam passar. A câmera
traseira fica fixa; as oblíquas têm limites de 6° de ângulo, 12 px de posição
e 3% de escala. Os contornos são renderizados novamente para verificar perdas.

| Caso / traseira e duas oblíquas | Traços distintos | Resultado |
| --- | ---: | --- |
| Baú | 1 | Evidência insuficiente; não ajustar |
| Pescador | 5 | Erros reservados 7,72 → 14,36 px e 8,78 → 14,32 px; recusado |
| Capivara | 4 | 61,37 → 61,36 px e 12,15 → 11,76 px; ganho insuficiente e um grupo inconsistente |

As câmeras anteriores foram mantidas nos três casos. Os pontos reservados
não entram no respectivo ajuste, mas toda a extração usa o mesmo conjunto de
desenhos. Isso não fornece profundidade verdadeira nem validação independente
do desenho. Os ensaios deixam claro que adicionar correspondências locais
de aparência, sozinho, ainda não resolve o alinhamento das peças.

Relatórios: [baú](experimentos/tracos-bau-2026-12-10.json),
[pescador](experimentos/tracos-pescador-2026-12-10.json),
[capivara](experimentos/tracos-capivara-2026-12-10.json).

## Pintura: preencher apenas pequenas regiões sem observação

`app/local_paint.py` estima cores a partir de oito vizinhos observados a até
1% da maior dimensão do modelo. Os vizinhos devem pertencer à mesma região
conectada, à mesma faixa de orientação de normais e ao mesmo ID de peça,
quando disponível. As normais precisam concordar e a variação de cor por
canal deve ficar até 0,08 na escala 0–1. As regiões geométricas não equivalem
a peças semânticas.

A opção **Completar pequenas falhas de cor · experimental** exige prancha
multivista e verificação de oclusão por raios. Permanece desativada por padrão.
Não modifica regiões observadas nem as regiões protegidas pelo refinamento
do rosto ou das rodas. Lacunas grandes, fontes discordantes e superfícies
desconectadas são recusadas. Não recupera logotipos, desenhos ou detalhes
ocultos: o resultado é uma estimativa local de cor.

Na comparação com arquivos existentes, o script exige o mapa de observação
gravado na geração. Mapas do rosto/rodas protegem suas regiões; cores de
diagnóstico desconhecidas também são protegidas. Igualdade com o marrom
padrão, sozinha, não é considerada prova de uma lacuna.

| Comparação a 1.024 px | Texels preenchidos | Fração dos texels ocupados |
| --- | ---: | ---: |
| Baú | 21.046 | 2,70% |
| Pescador | 16.478 | 2,66% |
| Capivara | 5.069 | 0,82% |

Todos os demais pixels foram preservados exatamente dentro de cada par.
As duas variantes usam a mesma textura original redimensionada por vizinho
mais próximo, geometria, UVs e câmeras. As ampliações mostram limpeza local,
especialmente em regiões uniformes; as grandes emendas e a pintura indevida
no estepe continuam visíveis. Essas frações não são notas de fidelidade,
nem porcentagens de qualidade ou de pixels da tela.

Relatórios: [baú](experimentos/lacunas-bau-2026-12-10.json),
[pescador](experimentos/lacunas-pescador-2026-12-10.json),
[capivara](experimentos/lacunas-capivara-2026-12-10.json).
Comparações completas e ampliações ficam em `data/experiments/local-paint-v2/`,
fora do Git. Os recortes foram escolhidos automaticamente pela maior alteração
local nas duas vistas traseiras; não representam uma nota visual do objeto inteiro.

## Integração e validação

Job completo do baú: `ab425c5c-d447-4f1c-a1bb-5158c958e35c`, derivado de
`829242db-af16-49bf-ae80-d16ea758aadb`, sem nova inferência neural.
Geometria e UVs permanecem idênticas ao controle nos três LODs fechados e
orientados de 8.000 / 4.000 / 2.000 faces. A fração preenchida foi 3,80% / 2,78%
/ 1,02% nos atlas de 2.048 / 1.024 / 512 px; a densidade dos texels influencia
o teste de vizinhança, portanto os números não são invariantes à resolução.
Os 49 artefatos do primeiro baú seguem intactos. O ZIP passou na integridade.
[Registro da integração](experimentos/lacunas-bau-integracao-2026-12-10.json).

Godot 4.7.1 importou os três LODs do baú com mapas de normais e tangentes,
além da colisão. Os pares do pescador e da capivara também importaram.
**125 testes Python e 23 JavaScript passaram.** Os testes incluem recuperação
de deslocamentos sintéticos, recusa de evidência vazia, proteção de regiões
observadas, descontinuidade, cores discordantes, escala e combinação de parâmetros.

API: `local_paint_completion: true` junto de `precise_visibility: true`.
A interface restaura a opção salva mesmo se as capacidades do servidor ainda
estiverem carregando. O mapa **Cores estimadas nas lacunas** mostra estimativas
em roxo e regiões observadas em verde. A opção e o modelo foram conferidos
no navegador.

A revisão encontrou e corrigiu um defeito dos GLBs de diagnóstico com relevo:
os mapas ainda usavam os UVs anteriores à separação dos cantos para tangentes.
Agora usam os UVs do modelo final; o teste de exportação com mapas de normais
também verifica que o diagnóstico mantém textura e um UV por vértice.

```powershell
./.venv/Scripts/python.exe scripts/experiment_view_tracks.py data/models/ID --output data/experiments/tracos-novos
./.venv/Scripts/python.exe scripts/experiment_local_paint.py data/models/ID --output data/experiments/lacunas-novas
./.venv/Scripts/python.exe scripts/refine_turnaround_cached.py ID --output data/experiments/integracao-nova --local-paint-completion
```

O último comando também habilita a verificação por raios. Use pastas novas.

Próxima etapa: identificar componentes distinguíveis, como fechadura,
dobradiças, botas e estepe, para evitar associações entre motivos repetidos;
validar suas correspondências e os contornos antes de alterar câmeras. Depois,
refinar fontes de pintura por identidade de peça. A animação segue posterior
à correção de forma e material.
