# Oclusão da pintura e ensaio de câmeras

Registro de 10 de dezembro de 2026. Dois problemas foram tratados
separadamente: escolher uma câmera coerente e impedir que uma projeção
atravesse superfícies próximas. A proteção de oclusão não resolve o primeiro.

## Pintura: primeira superfície visível

O amostrador anterior aceitava projeções cuja posição rasterizada estivesse
a menos de 2% da extensão do objeto do ponto consultado. Um teste com duas
camadas próximas reproduziu o defeito: a cor da camada frontal também
atingia a camada oculta, mesmo com normais apontadas para a câmera.

`app/projection_visibility.py` verifica o primeiro encontro de cada raio
entre câmera e ponto da superfície. O ponto deve coincidir com esse encontro,
com tolerância de 0,001% da maior extensão do LOD. O teste usa o próprio LOD,
não o mestre denso, e processa consultas em blocos. A rotina usa Embreex na
CPU; a inferência neural continua na GPU local.

A opção **Verificar oclusão por raios · experimental** está disponível para
pranchas multivista, desativada por padrão. API: `precise_visibility: true`;
CLI de refinamento em cache: `--precise-visibility`. A proteção alcança as
fontes gerais, patches do rosto e fontes usadas pelo pintor de rodas. Não
atribui identidade semântica às peças: duas regiões visíveis ainda podem
receber cores incorretas se a câmera estiver desalinhada.

## Comparação isolada em três casos

Os pares usam exatamente a mesma geometria, UVs, câmeras e amostrador
genérico, com textura de 1.024 px. Não repetem refinamentos regionais de
cabeça/rodas. As porcentagens se referem aos texels UV ocupados, incluindo
regiões internas e ocultas; não são notas de qualidade nem porcentagens dos
pixels vistos pelo jogador.

| Caso | Texels alterados | Passaram a não ter fonte válida | Reatribuídos a outra fonte visível |
| --- | ---: | ---: | ---: |
| Baú | 0,777% | 0,776% | 0,002% |
| Pescador | 0,863% | 0,760% | 0,103% |
| Capivara | 2,824% | 2,764% | 0,061% |

O efeito visual foi discreto. A principal mudança foi recusar amostras
ocultas, aumentando áreas com cor estimada; não houve recuperação de pintura
ausente. A cobertura de fontes válidas caiu de 71,22% para 70,44% no baú,
83,78% para 83,02% no pescador e 65,55% para 62,78% na capivara. Isso impede
promover o filtro como solução completa de pintura.

Tempo observado para amostrar/pintar/exportar cada variante, sem inferência:
baú 2,29 → 2,80 s; pescador 2,04 → 2,77 s; capivara 1,74 → 1,96 s.
Uma execução por variante no ambiente do README; não é benchmark estável
nem medição em dispositivo mobile.

Relatórios: [baú](experimentos/oclusao-bau-2026-12-10.json),
[pescador](experimentos/oclusao-pescador-2026-12-10.json) e
[capivara](experimentos/oclusao-capivara-2026-12-10.json).

## Integração completa e navegador

O job `829242db-af16-49bf-ae80-d16ea758aadb` recalculou a exportação sobre o
volume do baú `d99ec210-92f4-441c-aef6-dff2a487ee67`, com a opção ligada,
relevo e proteção de acessórios finos. Não houve nova inferência neural.
Geometria e UVs dos três LODs foram comparadas e permaneceram idênticas ao
controle. Os LODs de 8.000 / 4.000 / 2.000 faces estão fechados e orientados.
Godot 4.7.1 importou os três com mapas de normais e tangentes, além da colisão.
O ZIP passou na integridade. Os 49 artefatos do primeiro baú continuam intactos.
[Verificação registrada](experimentos/oclusao-bau-integracao-2026-12-10.json).

A interface restaura a opção de um job salvo e a desabilita quando o servidor
não anuncia capacidade. A prancha completa passa a abrir com enquadramento
3D estável; selecionar uma vista mantém o alinhamento à referência. O baú
foi aberto no navegador e conferido sem erros no console. Capturas e GLBs
ficam em `data/experiments/first-hit-v2/`, fora do Git.

## Câmeras: hipótese testada e não promovida

`app/edge_alignment.py` compara bordas internas de normais geométricas com
linhas da imagem. Usa distância unilateral: uma faixa pintada não precisa
ter geometria correspondente. Evidência vazia não recebe erro zero. A opção
`edge_weight` do ajustador é interna, com padrão zero; a geração mantém o
ajuste de câmeras anterior.

No baú, as duas oblíquas não passaram no critério local de contorno/bordas.
A lateral passou esse critério, mas a elevação virou negativa e o erro RGB
contra a pintura existente cresceu de 0,0343 para 0,0795. A traseira trouxe
um ganho local. No pescador, nenhuma das duas oblíquas passou. Não há ganho
consistente para promover o método. O RGB usa a pintura já gerada, portanto
também pode enviesar a avaliação; não é uma verdade de calibração.

O ajuste e a avaliação usam a mesma imagem; avaliar em resolução maior não
é validação independente. Nenhuma câmera de produção ou referência original
foi modificada. Relatórios: [baú](experimentos/bordas-camera-bau-2026-12-10.json)
e [pescador](experimentos/bordas-camera-pescador-2026-12-10.json).

## Reprodução e próxima etapa

```powershell
./.venv/Scripts/python.exe scripts/experiment_projection_visibility.py data/models/ID --output data/experiments/oclusao-nova
./.venv/Scripts/python.exe scripts/experiment_edge_cameras.py data/models/ID --output data/experiments/cameras-novas
```

Usar pastas novas. Os testes automatizados passaram: **115 Python e 22
JavaScript**. Incluem camadas próximas, invariância de escala, consultas em
blocos, evidência de bordas vazia, parâmetros incompatíveis e comportamento
da câmera inicial. Não provam fidelidade neural nem qualidade da pintura.

Próximo ciclo: combinar correspondências locais de peças identificáveis com
restrições entre câmeras, reservando uma vista fora do ajuste. Depois, ampliar
as fontes válidas por peça para preencher as lacunas recusadas pelos raios,
e tratar o estepe sem transferir pintura da carroceria. A geometria e as
imagens de controle devem continuar preservadas; animação permanece posterior.
