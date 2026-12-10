# Capivara: perfil de geometria e alinhamento

Ensaio de 9 de dezembro de 2026, mantendo as quatro referências preparadas
do controle `58586698-fe2e-4c0a-8507-299597fc7e84` e a semente 12345.

| Perfil | Faces | IoU com câmeras fixas | IoU com recalibração diagnóstica |
| --- | ---: | ---: | ---: |
| Turbo 256 | 497.708 | 0,9359 | 0,9359 |
| Turbo 384 | 1.122.500 | 0,9357 | 0,9365 |
| Standard 384 | 1.129.496 | 0,9349 | 0,9410 |

São médias das quatro silhuetas a 512 px, não notas gerais de qualidade.
O Turbo 384 levou 218,0 s internos e o Standard 335,5 s, ambos com pesos em
cache. Os picos alocados pelo PyTorch foram de 2.514 e 2.893 MiB. As duas
novas malhas ficaram fechadas e orientadas.

Na inspeção, o Standard mudou nariz, lenço, folhas e estepe; algumas
superfícies ficaram mais definidas, outras permaneceram fundidas ou
perderam traços. Mais faces não resolveram olhos e pinturas. O perfil
Standard não foi promovido automaticamente.

## O que a recalibração esclareceu

O avaliador agora aceita `--refit`. Ele mantém a geometria e compara as
câmeras fixas com câmeras ajustadas novamente à silhueta de cada candidato.
O ganho no Standard mostra que parte do erro em câmera fixa depende do
enquadramento. Não prova que todas as proporções estejam certas: ajustar
câmeras por vista pode esconder contradições entre desenhos.

Essas câmeras são somente diagnósticas; não substituem as câmeras de
produção nem deformam o modelo. A correção estrutural de posições e peças
continua pendente. O próximo critério é verificar enquadramento e traços
locais em conjunto, sem ganhar uma vista prejudicando as demais.

[Relatório completo](experimentos/capivara-perfis-cameras-2026-12-09.json).
Renderizações locais: `data/experiments/dense-extraction-v3/comparison`.

```powershell
./.venv/Scripts/python.exe scripts/evaluate_dense_silhouettes.py data/models/58586698-fe2e-4c0a-8507-299597fc7e84 data/experiments/dense-extraction-v3/capy-turbo-384 data/experiments/dense-extraction-v3/capy-standard-384 --refit --output data/experiments/dense-extraction-v3/silhouettes-refit.json
```
