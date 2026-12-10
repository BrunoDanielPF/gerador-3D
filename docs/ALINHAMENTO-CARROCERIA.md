# Janela, lanternas e proteção da pintura — 10/12/2026

## Resultado

Foi implementado um alinhamento local da amostragem da carroceria, com quatro hipóteses de correspondência: dois cantos superiores visíveis do vidro traseiro e os centros das duas lanternas. A janela é escolhida pelo contexto das lanternas, evitando confundir o vidro lateral mais largo com o traseiro. Os pontos da vista traseira precisam atingir superfícies de aparência compatível na malha antes do ajuste.

O ajuste usa uma traseira oblíqua e verifica a oposta, que não participa do cálculo dos parâmetros. O teste é repetido no sentido inverso. Exige melhoria média de pelo menos 15% e erro máximo de 8 px em cada ponto da vista reservada, em imagens de 512 px. São regiões/cantos aproximados, não pontos físicos anotados como verdade de referência.

| Capivara, correspondências revisadas | Média anterior | Média candidata | Maior erro candidato | Decisão |
| --- | ---: | ---: | ---: | --- |
| Ajusta esquerda; verifica direita | 13,31 px | 4,29 px | 6,88 px | Vista direita elegível para ensaio |
| Ajusta direita; verifica esquerda | 15,19 px | 6,80 px | 14,10 px | Vista esquerda recusada |

O alinhamento completo não foi aprovado. Somente a correção que passou na **vista reservada direita** entrou no candidato isolado; a projeção esquerda foi preservada. As câmeras globais, a geometria e as referências não foram alteradas. Trata-se de escala e deslocamento no plano da imagem para amostragem da carroceria. A hipótese de simetria usada para transferir o ajuste precisa de validação por objeto.

Os ensaios anteriores com amostras internas do vidro e com escalas independentes por eixo foram guardados localmente e não aprovaram o ajuste completo. A revisão dos pontos melhora a definição das correspondências; não houve relaxamento dos limites de erro. Como os casos foram examinados durante o desenvolvimento, as vistas reservadas não constituem um benchmark de imagens inéditas.

## Estampas e cores

`artwork_guard` protege marcas escuras e bordas de contraste da textura existente, com margem de dois pixels. É uma proteção conservadora por aparência: inclui sombras e emendas UV e não reconhece semanticamente toda estampa possível. As regiões selecionadas permaneceram **idênticas pixel a pixel** ao controle nos três LODs. Rodas e a região candidata do estepe continuam protegidas separadamente.

A transferência ainda exige duas observações visíveis de painéis, sem sobreposição visível do estepe, com cores concordantes. Em vez de promediar fontes, escolhe uma fonte participante do par concordante por região espacial. São quatro regiões em torno do estepe, não quatro painéis identificados semanticamente. Onde a fonte escolhida não tem suporte, mantém a pintura anterior.

Foram comparados controles na mesma malha e com as mesmas máscaras:

- `body-v3`: ensaio anterior recusado, sem proteção das estampas.
- `body-v6`: proteção de marcas/contornos e fonte por região, sem novo alinhamento.
- `body-v7`: a mesma proteção, adicionando somente o ajuste validado na direita.

O candidato final tem 1.816, 274 e 30 texels elegíveis à aplicação nos três LODs. Contagem de texels não mede qualidade visual. A proteção evita a regressão grande do para-choque vista em v3, mas a alteração visual em relação ao controle preservado é discreta. **Os arcos de pintura duplicada e as emendas grandes continuam visíveis.** O candidato permanece experimental e não foi promovido ao gerador padrão.

## Outros modelos e preservação

O gato chegou à extração dos componentes, mas um ponto do vidro não foi confirmado na superfície pintada. O sistema recusou o ajuste, em vez de forçar a correspondência. Pescador e baú recusaram por ausência de contexto repetido de veículo. Os três GLBs e metadados desses controles permaneceram iguais por hash. Isso demonstra abstenção nesses casos; não demonstra melhoria visual neles nem generalização para novos veículos.

As três malhas candidatas foram comparadas ao controle: posições, faces, UVs, normais, tangentes, IDs de peças e imagens de relevo permanecem iguais. O modelo principal do job `cf282af0-1b92-48a2-a662-81a77c083314` não foi substituído. O navegador oferece a variante separada **Carroceria · pintura protegida (parcial)** e os diagnósticos de alinhamento/texturas na pipeline. A variante navegável é o LOD principal; os outros LODs estão nos experimentos locais.

## Evidências e reprodução

Relatório numérico: `docs/experimentos/alinhamento-carroceria-2026-12-10.json`. Evidências locais: `data/experiments/body-alignment-v6/capy/landmark-comparison.jpg`, `data/experiments/body-alignment-v5/cat/landmark-comparison.jpg`, `data/experiments/body-v6/capy/` e `data/experiments/body-v7/capy/`. Imagens, referências e GLBs não são distribuídos pelo Git.

Os scripts `experiment_body_alignment.py`, `experiment_body_panels.py` e `publish_body_alignment_review.py` documentam parâmetros com `--help`. Use pastas novas. O ensaio de pintura verifica hashes das referências e compatibilidade das matrizes antes de usar um alinhamento. Máscaras da rodada anterior foram reutilizadas; não houve nova inferência neural de geometria.

Validação: **153 testes Python e 27 JavaScript**, `npm run check`, atributos reais dos três GLBs e abertura da variante no navegador. Os testes não comprovam fidelidade visual plena.

## Próxima hipótese

As referências laterais podem fornecer observações dos painéis que ficam ocultos nas três traseiras. O próximo ensaio deve incluir essas fontes com máscaras próprias e rastrear separadamente as bordas reais do pneu e da carroceria, mantendo a proteção de estampas. A calibração esquerda e as regiões sem duas fontes válidas continuam pendentes. Animação permanece posterior ao refinamento visual.
