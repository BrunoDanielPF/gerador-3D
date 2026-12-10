# Teste independente: gato e carro com rosto de gato

## Protocolo preservado

Prancha nova enviada pelo usuário, sem adaptar parâmetros ou limiares ao
gato. O teste foi executado no fluxo normal via API, com reconstrução neural
nova, sem reaproveitar a malha ou os controles de profundidade da capivara.
O código de `app/*.py` e `scripts/*.py` foi registrado por SHA-256 antes da
execução e verificado novamente ao final: nenhum arquivo mudou.

Parâmetros iguais ao controle: Hunyuan3D-2mv Turbo, seed 12345, 8 passos,
resolução 256, 8.000 triângulos, textura 2048, refinamento regional e rodas
habilitados. Mudaram a imagem, o nome e o registro explícito da ordem padrão
das oito vistas. A imagem tem 1280 × 853 pixels. As quatro vistas cardinais
condicionam a geometria; as outras quatro ficam disponíveis para inspeção.

Geração: `70563453-41f7-4c18-99b0-1822614d8890`. Tempo: 158,0 segundos; pico
de memória CUDA registrado: 2514 MiB. A malha neural tem 490.578 triângulos,
diferente da fonte da capivara, com 497.708 triângulos.

Protocolo, hashes, parâmetros e evidências ficam em
`data/experiments/generalization-cat-v1/`. Os prints de frente e traseira
foram capturados no navegador e reunidos em `prints-gato-mobile.jpg`.

## O que funcionou

- O fluxo produziu um novo GLB, três LODs de 8.000 / 4.000 / 2.000 triângulos
  e colisão de 124 triângulos. Todos importaram no Godot; ZIP íntegro.
- A cauda aparece no volume reconstruído. Isso não significa que seu
  contorno, profundidade ou textura sejam perfeitos.
- As quatro rodas de rodagem passaram no ajuste circular, com RMS de
  1,56 pixel nos alvos observados. Não é uma precisão 3D física.
- A correção experimental de estepe não foi aplicada. No teste separado de
  disponibilidade, faltou uma hipótese de roda traseira central, e a exigência
  de três vistas recusou o ajuste. Nas oblíquas, o seletor chegou a confundir
  rodas de rodagem com candidatos a estepe: a regra individual ainda é frágil.

## Falhas novas e falhas que se repetiram

**Personagem e carro confundidos pelo detector.** A caixa selecionada como
cabeça na frente cobre aproximadamente `[138, 90, 374, 423]` na referência
normalizada de 512 pixels, incluindo grande parte do veículo. Há outra caixa
grande nas costas; a cabeça não foi detectada em duas oblíquas. O carro também
tem rosto e orelhas, enquanto o gato possui focinho e bigodes diferentes dos
da capivara. Confiança elevada do detector ou do SAM não prova identidade
semântica correta.

O refinamento do rosto não foi aplicado. Faltaram as referências locais
necessárias; o relatório indica `No oblique head reference passed the local
alignment threshold`. O fallback não é um reconhecimento semântico automático
da confusão observada: a revisão visual é que identificou esse erro. Não houve
validação bem-sucedida de olhos/narinas felinos nem calibração angular do gato.

**Bordas finas e pintura.** Bigodes, contornos do rosto, cachecol e transições
continuam irregulares. A pintura da cauda gera emendas perto da janela e da
carroceria, reproduzindo a classe de problema que já apareceu no estepe.

**Topologia em LODs reduzidos.** Após soldar apenas posições exatamente iguais
para desconsiderar as divisões de UV, o principal ficou fechado. Os LODs 1 e 2
apresentam respectivamente 7 e 8 arestas com mais de duas faces incidentes.
Não há arestas de contorno abertas nesse diagnóstico, mas as ligações são
inválidas para um sólido manifold. Importar no Godot não detecta nem resolve
esse defeito. A validação de LODs do protótipo estrutural da capivara ainda
não é uma garantia do fluxo normal aplicado a outros objetos.

## Medições auxiliares e limites

IoU da silhueta: frente 0,9114; esquerda 0,9308; traseira 0,9114; direita
0,9396. As câmeras já são ajustadas aos desenhos e a textura usa essas mesmas
referências. Esses números não devem ser apresentados como porcentagem de
fidelidade global ou prova independente de profundidade correta.

As oblíquas, que não condicionaram a forma neural, tiveram IoUs entre 0,8884
e 0,9162 na inspeção. Suas câmeras também foram ajustadas ao contorno de cada
referência, sem usar a cor. Portanto, são diagnósticos, não câmeras físicas
conhecidas. Elas foram mantidas no relatório de inspeção, sem alterar as
câmeras ou a textura da geração original.

O resultado visual não foi aprovado globalmente. Uma prancha nova da mesma
família de carros estilizados não prova ausência de viés, mas expôs falhas
que não eram evidentes no teste concentrado na capivara.

## Próxima estratégia

1. Distinguir personagem e veículo por instâncias/regiões e exigir coerência
   de identidade entre vistas; não elevar apenas o limiar de confiança.
2. Levar a verificação de topologia de cada peça/LOD ao fluxo normal,
   mantendo a identidade das peças durante redução e UV.
3. Restringir as fontes de pintura ao elemento correto, usando cauda e
   estepe como dois casos de regressão da mesma classe de vazamento.

Este gato deve ser preservado como caso de regressão após orientar mudanças.
Quando ele for usado para ajustar o gerador, deixará de ser um teste reservado;
a validação seguinte deve incluir outra imagem ainda não usada para ajustes,
preferencialmente com geometria, paleta ou categoria diferentes.
