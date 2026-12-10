# Ângulos das câmeras e profundidade do estepe

## Resultado desta etapa

Implementado o ajuste angular limitado, validado com contornos renderizados
novamente e traços reservados. O candidato foi recusado: melhorar os contornos
não melhorou os detalhes internos de maneira consistente. A geração final
mantém exatamente o volume neural e os pixels da textura do controle.

Em paralelo, foi testada a reconstrução do estepe como peça circular separada.
O ajuste dos limites em três vistas passou, mas a junção com a carroceria
continua irregular. O protótipo permanece separado do modelo final e sem a
pintura da referência. Importar no Godot não significa aprovação visual.

Geração integrada: `322559ad-8343-4d8e-8a0a-e6f91bf7401f`, 63,7 segundos de
refinamento sobre volume em cache. Controle:
`58586698-fe2e-4c0a-8507-299597fc7e84`.

## Ajuste angular

O otimizador pode orbitar a câmera até 6° em yaw/pitch em torno da região da
cabeça, deslocar o enquadramento até 12 pixels e alterar a escala em até 3%.
A frente permanece fixa. Pontos 3D livres são ajustados conjuntamente.

Durante o ajuste, amostras 3D dos contornos inicialmente visíveis são uma
aproximação local. Como mudanças de ângulo alteram a oclusão, a aprovação usa
uma rasterização nova da malha inteira da cabeça para cada câmera candidata.
As mesmas verificações de traços reservados são repetidas nas duas direções.

| Traços reservados | Erro anterior | Erro angular | Resultado |
| --- | ---: | ---: | --- |
| Narinas, treinando com olhos | 22,63 px | 19,51 px | Redução de 13,78% |
| Olhos, treinando com narinas | 27,16 px | 30,27 px | Piora de 11,46% |

A IoU lateral passou de 0,7972 para 0,8583 à esquerda e de 0,7799 para
0,8558 à direita na primeira rodada. Apesar disso, limites de correção foram
atingidos e os detalhes continuaram fora da tolerância normalizada de 5%.
Não ampliar os limites apenas para diminuir um erro de ajuste.

Essas medições refletem concordância com desenhos e câmeras aproximadas,
não precisão física de reconstrução. A identidade das narinas também é uma
hipótese. Um teste exploratório de associações alternativas encontrou
resíduos diferentes: não se pode atribuir todo o desacordo apenas à câmera.

Evidências: `data/experiments/angular-calibration-v1/` e
`data/experiments/angular-calibration-integration/result.json`.

## Estepe por peça

A hipótese é um cilindro rígido circular, com eixo paralelo à traseira do
veículo. O detector precisa fornecer uma hipótese de estepe em traseira e
nas duas oblíquas. Rodas de rodagem mais baixas não são usadas como estepe.
Centro, raio e espessura são ajustados a duas vistas. A terceira não entra no
ajuste. A espessura oculta é inferida, com um prior fraco, e não uma medição.

| Ajuste | Vista reservada | RMS dos quatro limites da caixa |
| --- | --- | ---: |
| Traseira + traseira 3/4 esquerda | Traseira 3/4 direita | 5,16 px |
| Traseira + traseira 3/4 direita | Traseira 3/4 esquerda | 2,33 px |

As espessuras estimadas foram 0,188 m e 0,156 m. Essa diferença de 3,3 cm
mostra a incerteza que ainda existe na profundidade. Acertar uma caixa não
garante que toda a superfície, sua ligação ou sua pintura estejam corretas.

### Duas variantes preservadas

- `data/experiments/spare-depth-v1/`: retirada booleana do volume antigo e
  adição de pneu e disco separados. A cavidade e resíduos da forma fundida
  continuam visíveis na junção.
- `data/experiments/spare-depth-v2/`: suporte plano fechado atrás do estepe e
  normais separadas entre faces laterais e discos, evitando a aparência de
  disco inflado por médias de normais. A junção ainda não foi aprovada.

O LOD exportado com UV não era fechado para a operação booleana. Não foram
fechados buracos especulativamente: a operação usa o volume neural salvo,
que é fechado. A carroceria antes da redução também permaneceu fechada.
O LOD reduzido ainda apresenta bordas não fechadas; ele não foi promovido.

O protótipo tem 8.000 triângulos: 7.744 na carroceria/volume restante e 256
no estepe. Ele é um experimento estrutural e não reutiliza o refinamento das
quatro rodas de rodagem. As cores sólidas distinguem peças; não são pintura
da referência, e a marca de pata não foi aplicada. `overall_accepted=false`.

## Retomada após alterações no projeto

Preservadas as mudanças de conferência da prancha, retomada de geração,
etapas, comparação e conferência de exportação. A comparação foi estendida
com um seletor entre o modelo atual e o protótipo, mantendo o ângulo escolhido.
Carregamentos antigos não podem sobrescrever o estado de uma seleção nova.

As duas câmeras oblíquas traseiras ajustadas ao objeto foram anexadas como
câmeras de comparação, com seus recortes correspondentes. Elas não são
câmeras físicas conhecidas e não foram usadas na pintura do modelo final.
O servidor de revisão em 8766 foi reiniciado, sem jobs filhos em execução,
para carregar a nova opção de ordem das referências; o servidor 8765 não
foi alterado.

No navegador: abrir a geração, clicar em **Comparar referência e 3D**,
selecionar uma traseira e alternar **Modelo atual** / **Estepe · protótipo sem
pintura**. O aviso de protótipo permanece visível. O botão do protótipo
também está na etapa de refinamento e na galeria de prévias.

## Verificação e próxima correção

58 testes Python e 13 testes JavaScript passaram. Foram verificadas a
transformação angular, recuperação de erro sintético conhecido, ausência de
contaminação por traços reservados, recusa de dados inválidos, estepe em três
vistas, operação booleana apenas em fonte fechada e troca assíncrona entre
modelos na comparação. A sintaxe dos módulos JavaScript também passou.

Godot importou o modelo final, os três LODs e a colisão, além do GLB do
protótipo. O ZIP passou pela integridade; as prévias e os relatórios retornam
HTTP 200. A comparação de modelo e protótipo foi conferida no navegador,
incluindo as duas oblíquas traseiras, sem erros no console.

Próximo requisito para progredir visualmente: reconstruir a superfície de
carroceria junto ao estepe, preservar a identidade das peças durante a
redução/UV e verificar se não surgem frestas ou interseções. Só depois vincular
a pintura ao elemento correto, preservando a pata intencional e impedindo
amostras da carroceria sobre o pneu. A superfície neural sem textura também
deve ser avaliada: a pintura pode esconder irregularidades de forma.

Reprodução dos experimentos:

```powershell
.\.venv\Scripts\python.exe scripts/analyze_feature_tracks.py 58586698-fe2e-4c0a-8507-299597fc7e84 --output data/experiments/angular-calibration-v1
.\.venv\Scripts\python.exe scripts/experiment_spare_geometry.py 58586698-fe2e-4c0a-8507-299597fc7e84 --output data/experiments/spare-depth-v1
.\.venv\Scripts\python.exe scripts/experiment_spare_geometry.py 58586698-fe2e-4c0a-8507-299597fc7e84 --output data/experiments/spare-depth-v2 --backplate --fit-cache data/experiments/spare-depth-v1/result.json
```


## Junção suave e três LODs fechados (ciclo seguinte)

Evidência: `data/experiments/spare-depth-v3/` e `spare-depth-v4/`.
A versão 3 reconstruiu um apoio plano local, mas introduziu uma placa
retangular aparente e não foi promovida. A versão 4 comprime suavemente o
volume fundido antigo na direção da profundidade, mantendo uma espessura
positiva, em vez de escavar uma cavidade ou acrescentar uma placa.

A alteração é uma hipótese estrutural, não profundidade medida: afeta 4,82%
dos vértices da fonte, com deslocamento máximo de 0,242 m no volume antigo
do estepe. Superfícies dianteiras, pontos fora da região e a faixa inferior
protegida ficam exatamente fixos. Não se afirma que toda a região anatômica
do para-choque foi identificada semanticamente. O acabamento visual ainda
precisa de revisão, e o resultado não substitui o modelo pintado final.

Foi identificada outra causa de falha: a redução quadrática deixava
ligações degeneradas/não manifold. A nova rotina valida o sólido na precisão
float32 da exportação, sem solicitar preenchimento de buracos ou solda de
bordas por tolerância. Não usar processamento automático de união de vértices
ao reconstruir a malha validada: isso pode unir regiões próximas e reintroduzir
ligações inválidas. A quantização observada foi inferior a 0,0000001 m.

Após a exportação, carroceria, pneu e disco foram verificados separadamente:

| LOD | Triângulos totais | Carroceria fechada | Pneu/disco fechados |
| --- | ---: | --- | --- |
| Principal | 7.988 | Sim | Sim |
| 1 | 3.992 | Sim | Sim |
| 2 | 1.990 | Sim | Sim |

Os arquivos GLB retêm três nós: `body`, `spare_tire`, `spare_hub`. Nas peças
com normais separadas, a verificação de fechamento solda apenas as posições
coincidentes após a leitura; a carroceria usa diretamente a topologia exportada.
Godot importou os três arquivos. O gate de topologia passou; o gate de pintura
continua sem verificação, pois são variantes sem a pintura da referência.
`overall_accepted` permanece falso.

61 testes Python e 13 JavaScript passaram. A comparação do novo protótipo
foi conferida no navegador sem erros no console. Foram salvos prints reais,
sem edição generativa, em `data/experiments/mobile-review/`: o resultado
pintado preservado e a nova variante estrutural estão identificados em
`prints-progresso-atual.jpg`, em formato vertical para celular.

A próxima etapa é melhorar o acabamento da junção sem introduzir placas ou
resíduos, verificar sobreposições entre as peças e então aplicar UV/pintura
por elemento nos três LODs. Fechamento topológico não comprova fidelidade
visual, ausência de interseções ou encaixe da pintura.

Reprodução da variante atual:

```powershell
.\.venv\Scripts\python.exe scripts/experiment_spare_geometry.py 58586698-fe2e-4c0a-8507-299597fc7e84 --output data/experiments/spare-depth-v4 --smooth-junction --closed-lods --fit-cache data/experiments/spare-depth-v2/result.json
```
