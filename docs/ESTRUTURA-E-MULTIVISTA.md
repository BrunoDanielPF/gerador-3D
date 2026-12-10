# Estrutura, nitidez e coerência em 360 graus

## Diagnóstico confirmado

A projeção de uma imagem preservava aproximadamente 23% dos texels do atlas.
As outras regiões dependiam das cores aproximadas do TripoSR. A melhoria de
cor na vista original não comprovava fidelidade lateral/traseira. A auditoria
agora renderiza seis direções, com cor e com material neutro, diretamente do GLB.

## Experimentos com a primeira referência

| Experimento | Resultado observado | Decisão |
|---|---|---|
| Rodas regulares, simétricas, ajuste por marcações manuais | Rodas circulares, dois eixos; erro RMS de 9,61 px nas medidas 2D usadas pelo ajuste | Útil como hipótese estrutural; ainda exige adaptação dos para-lamas |
| Pintura em quatro vistas, influência 1,0 | Laterais e costas com cores mais coerentes; traseira ainda simplificada | Candidato experimental para comparação |
| Pintura em quatro vistas, influência 2,0 | Mais estampas e nitidez, mas frente copiada na traseira | Rejeitado como resultado final |
| Pintura em seis vistas, influência 1,4 | Melhor cobertura potencial; traseira ainda ganha elementos frontais | Rejeitado como solução de fidelidade |

O teste de rodas usa centros/limites aproximados marcados na referência original,
transformados para o recorte preparado. Largura fixa, raios iguais e simetria dos
eixos são hipóteses. Uma imagem não determina profundidade e escala únicas:
erro baixo na projeção não prova posição 3D correta. A remoção das rodas antigas
usa operações booleanas e mantém o corpo fechado, mas pode criar folgas no
encaixe com os para-lamas. As rodas ainda estão consolidadas no GLB estático.

O orçamento resultante é 7.984 / 4.728 / 3.814 triângulos. O custo das peças
adicionadas está incluído; não se trata dos antigos LODs de 8k / 4k / 2k.

Artefatos locais:

- `data/experiments/progressao-360-estrutura-pintura.png` — antes, rodas, pintura.
- `data/experiments/wheel-constraints/fit.json` — marcações, transformação e erro.
- `data/models/36d9bd61-0eca-4d46-aebe-7e2afbb4b431` — rodas regulares.
- `data/models/0fb7ff7a-0bec-47bd-8901-9b39206e4e55` — rodas + pintura 1,0.
- `data/experiments/paint-upright/benchmark.json` — quatro vistas, 41,84 s, pico CUDA 2.358,66 MiB.
- `data/experiments/paint-reference2` — influência 2,0, duplicação frontal.
- `data/experiments/paint-six-1p4` — seis vistas, 48,48 s, pico CUDA 2.533,69 MiB.

Os tempos de pintura excluem importação dos módulos Python e download. São dez
passos efetivos Turbo. O código original exibe uma barra com total 30, embora
selecione dez timesteps; o benchmark foi ajustado para registrar dez.

O primeiro teste de controles ficou invertido. A comparação visual detectou o
problema: o rasterizador oficial utiliza a ordem vertical do framebuffer junto
com uma transformação de eixos refletida. O adaptador OpenGL foi corrigido e
ganhou teste com objeto assimétrico. Também foi necessário preservar a identidade
do dicionário de atenção de referência ao alternar os dois UNets entre CPU e GPU;
o envio recursivo de argumentos do offload padrão copiava esse cache e perdia suas
escritas. Os pesos opcionais IP-adapter do arquivo safetensors são identificados
explicitamente e não utilizados pela arquitetura dual-stream do código fixado.

## Estratégia adotada

1. Receber referências nomeadas do mesmo objeto e separar cada vista.
2. Reconstruir a forma com um modelo realmente condicionado por várias vistas.
3. Aplicar restrições em peças mecânicas quando necessárias, preservando-as nos LODs.
4. Pintar superfícies observadas com a vista correta e teste de visibilidade.
5. Gerar apenas regiões sem observação e identificá-las como hipóteses.
6. Avaliar vistas em 3/4 e o GLB em 360 graus, incluindo inspeção sem textura.

Aumentar polígonos, tamanho do atlas ou influência da imagem isoladamente não
resolveu a coerência traseira. As variantes reprovadas foram preservadas para
comparação; não substituem automaticamente o gerador padrão.

## Prancha enviada posteriormente

A nova entrada contém frente, frente 3/4 esquerda, lateral esquerda, traseira 3/4
esquerda, traseira, traseira 3/4 direita, lateral direita e frente 3/4 direita.
O adaptador `prepare_reference_sheet.py` exige explicitamente essa ordem 4x2;
não reconhece semanticamente a orientação de uma prancha arbitrária. Remove a
faixa inferior das legendas e o fundo antes de preparar cada imagem.

Quatro vistas cardinais condicionam o Hunyuan3D-2mv Turbo; quatro vistas em 3/4
ficam reservadas para diagnóstico. O teste com somente frente usa o mesmo modelo,
semente, passos e resolução para evitar atribuir a múltiplas referências uma
diferença causada pela troca de arquitetura. A revisão dos pesos é
`3a761b539b29fe4ff64714813aa9560fd66f5de0`.

Fonte do contrato do modelo: https://huggingface.co/tencent/Hunyuan3D-2mv.
Resultados medidos, mesmo Hunyuan3D-2mv Turbo, 8 passos, resolução 256 e 8.000
triângulos finais em ambos os casos:

| Medida | Somente frente | Frente + duas laterais + traseira |
|---|---|---|
| IoU média das quatro silhuetas de condicionamento | 0,8748 | 0,9346 |
| IoU média das quatro silhuetas em 3/4 reservadas | 0,8416 | 0,9048 |
| Pico CUDA do benchmark de forma | 2.325,58 MiB | 2.514,22 MiB |
| Tempo do benchmark de forma, excluindo importação Python | 88,96 s | 101,16 s |

Cada comparação ajusta a câmera dentro da orientação nomeada, com azimute
limitado a ±12 graus. A métrica é diagnóstica de silhueta 2D, sem câmera de
captura conhecida, e **não significa 90,5% de precisão 3D**. As vistas reservadas
não condicionaram a forma nem a primeira textura de quatro vistas; sua máscara
foi usada apenas na calibração da câmera de avaliação.

A forma multivista recupera o estepe e melhora a definição traseira e as
proporções laterais. A aplicação das referências deixa lanternas, vidros e
estampas traseiras legíveis. Ainda existem rodas/fendas irregulares na malha,
deslocamento de detalhes, distorções no topo e costuras entre projeções, incluindo
partes do rosto. A nitidez das vistas cardinais pode esconder esses problemas;
a comparação em 3/4 os expõe.

O teste adicional de textura com oito imagens reutilizou a mesma forma. As
vistas em 3/4 passam então a ser entradas de textura, portanto deixam de ser
reservadas para avaliar a aparência. Houve diferenças de cobertura, mas a
duplicação/deslocamento de detalhes do rosto não foi resolvida. Essa variante
foi preservada como experimento, sem trocar o padrão de quatro vistas da UI.

Artefatos:

- `data/experiments/turnaround-input/prepared-sheet.png`: recortes sem fundo/legendas.
- `data/experiments/turnaround-front`: benchmark com somente frente.
- `data/experiments/turnaround-four`: benchmark com quatro vistas.
- `data/experiments/turnaround-comparison.png` e `.json`: diagnóstico com vistas reservadas.
- `data/experiments/turnaround-texture4-vs8.png`: comparação real das duas texturas.
- `data/models/e836c3fa-ae8f-4ba1-a86c-67741e262010`: quatro vistas, forma em cache, refinamento de 16,4 s.
- `data/models/dd164b90-6a44-4dbe-a9e3-6f085434dd1f`: oito vistas de textura, forma em cache, refinamento de 47,7 s.
- `data/models/b430961d-b488-45c9-b33d-665de0a60446`: fluxo completo acionado pela UI, 118,4 s de pipeline e pico CUDA 2.514 MiB.

O modo **Prancha 4 × 2** está disponível na UI, com seletor de câmera e imagem
de referência. Usa `reconstruct_multiview.py` sem passar a prancha inteira pelo
motor de imagem única. O ZIP inclui as quatro referências nomeadas.

Verificações finais: 14 testes automatizados aprovados; sintaxe dos módulos JS
validada; `pip check` sem conflitos; Godot 4.7.1 importou as três malhas UV de
8.000 / 4.000 / 2.000 triângulos e a colisão de 124 triângulos. O teste completo
foi acionado pelo botão da interface e terminou com status `completed`. O ZIP
foi verificado e contém as quatro referências. Aproximadamente 75,3% dos texels
ocupados do LOD principal receberam alguma observação válida das quatro imagens;
isso mede cobertura de projeção, não fidelidade semântica ou nitidez.

## Próximo gargalo identificado

O ajuste global de câmera alinha a silhueta do conjunto, mas não garante que
olhos, focinho, pneus e acessórios coincidam localmente em cada projeção.
A estratégia seguinte deve usar peças/máscaras e pontos de correspondência
por parte, escolher regiões coerentes de cada referência e corrigir os encaixes
antes de consolidar a textura. Rodas precisam preservar circularidade e eixos
nos LODs; detalhes pintados não substituem essa estrutura. Um conjunto de vistas
geradas por rotação do mesmo modelo é mais consistente que oito desenhos
independentes com proporções e acessórios diferentes.


## Segundo teste: prancha branca preenchida

Entrada: `codex-clipboard-4f4f9fc3-d80d-4afd-9940-8c96bc5bb049.png`.
Geração: `74e72241-6694-476a-85c2-5c73292b9554`, via API normal, sem reaproveitar a forma anterior.

- Oito recortes completos, com remoção do fundo e exclusão das legendas.
- Quatro vistas condicionaram forma e textura; quatro vistas em 3/4 ficaram para diagnóstico.
- Pipeline: 109,2 segundos, pico CUDA de 2.514 MiB.
- LODs: 8.000 / 4.000 / 2.000 triângulos; colisão com 124 triângulos.
- Importação dos quatro GLBs no Godot aprovada e integridade do ZIP verificada.
- Cobertura de projeção no atlas principal: 77,01% dos texels ocupados.
- IoU média das quatro silhuetas em 3/4: 0,9049, com ajuste limitado de câmera. Não é precisão 3D.

Artefatos: `data/experiments/turnaround-white/comparison.png`, `comparison.json`,
`audit-360.png` e `job-result.json`. A comparação mostra as referências em cima,
o GLB texturizado no meio e a forma neutra embaixo.

O formato da prancha foi aceito. O resultado ainda não atende ao objetivo de
fidelidade: focinho/rosto duplicados em vistas oblíquas, mudanças de textura nas
transições, topo distorcido e rodas sem circularidade garantida. A silhueta boa
não detecta esses erros semânticos. O formato branco e as legendas padronizadas
não resolveram o gargalo do alinhamento por partes.

Há também uma ambiguidade de pose na entrada: nas vistas frontais em 3/4, o rosto
continua bastante frontal enquanto o carro gira; nas laterais, a cabeça fica em
perfil. Para uma reconstrução estática, a solicitação deve exigir câmera girando
em torno do conjunto rígido, sem a personagem olhar para a câmera ou mudar a pose.
Isso não elimina a necessidade de melhorar a projeção e a estrutura do gerador.


## Terceiro teste: pose revisada na prancha

Entrada: `codex-clipboard-d28486e7-15cc-44f8-bf7b-8113e611fe85.png`.
Geração: `16b7f0b0-1c1a-4808-b4c7-64553761988d`, nova inferência, mesmos
8 passos, semente 12345, resolução 256 e orçamento 8.000 triângulos.
Pipeline: 111,7 s; pico CUDA 2.514 MiB; cobertura de projeção 76,46%.
Os três LODs e a colisão passaram na importação Godot, e o ZIP foi verificado.

A cabeça acompanha melhor o carro nas vistas em 3/4 da entrada. Todas as células
sofreram alguma alteração de pixels; não é um experimento que isola exclusivamente
a pose. Foram preservadas quatro vistas de condicionamento e quatro de avaliação.

Ambos os modelos, anterior e atual, foram comparados com a NOVA prancha, com
câmeras ajustadas dentro da mesma orientação nomeada e azimute limitado a ±12 graus:

| Diagnóstico | Modelo anterior | Modelo atual |
|---|---|---|
| IoU média das quatro vistas cardinais | 0,9393 | 0,9366 |
| IoU média das quatro vistas em 3/4 | 0,9141 | 0,9097 |
| MAE RGB no primeiro plano comum das vistas em 3/4 | 0,1937 | 0,1978 |

Não houve ganho claro neste ensaio. As medidas são diagnósticos 2D e não comprovam
qualidade semântica nem precisão 3D. Em especial, a sobreposição de elementos do
rosto e as costuras seguem presentes, apesar da revisão de pose. A limitação da
projeção/calibração local do gerador não foi resolvida pela substituição da entrada.

Artefatos em `data/experiments/turnaround-pose-revised`: `comparison.png` e `.json`,
`audit-360.png`, `reference-heads.png`, `test-job.json` e `job-result.json`.
O comparador agora aceita `--reference-revision`, com rótulos anterior/atual,
para não confundir duas gerações multivista com a comparação antiga de uma/quatro vistas.
