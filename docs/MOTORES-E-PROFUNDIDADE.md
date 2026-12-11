# Motores de reconstrução e transferência de profundidade

Estudo de desenvolvimento E01/E02, executado em 11/12/2026. Foram comparadas duas arquiteturas já disponíveis localmente, com oito inferências novas: TripoSR e Hunyuan3D-2mini Turbo, em pescador, gato, capivara e baú. Nenhuma variante foi promovida à produção.

## Protocolo e rastreabilidade

Cada motor recebe o mesmo recorte RGBA frontal de 512 px, resolução de extração 256 e seed 12345, sem pintura ou redução de polígonos. Os processadores internos e tratamentos de fundo diferem; o ensaio compara os motores completos, não isola somente sua rede neural. Não é uma comparação direta com os mestres de produção condicionados por quatro vistas.

O enquadramento utiliza o centro e a extensão global do controle E00, escala uniforme e translação no plano da câmera frontal, mantendo fixa a profundidade do centro. Quatro orientações discretas são testadas pela silhueta frontal. A margem entre orientações é uma heurística e não confirma a identidade semântica dos lados. As outras sete vistas avaliam a geometria, com câmeras fixas, em 512 px. Os casos são conhecidos do desenvolvimento; não constituem teste independente de generalização.

O protocolo passou por duas correções: normalização do sentido das faces em cópias de avaliação e eliminação da ambiguidade entre escala e translação em profundidade. A ponte de extração TripoSR produzia orientação invertida das faces; corrigir essa orientação preserva posições e superfícies. As avaliações v1/v2 foram descartadas. A versão v3 reutiliza, com conferência de hashes, as oito malhas nativas da primeira execução; não representa oito inferências adicionais. Essas correções foram desenvolvidas sobre os casos conhecidos.

## Comparação de arquiteturas

Erro médio de contorno nas sete vistas reservadas; menor é melhor:

| Caso | TripoSR | Hunyuan mini | Contorno frontal TripoSR → mini |
| --- | ---: | ---: | ---: |
| Pescador | 6,904 px | 6,082 px | 1,490 → 1,905 px |
| Gato | 15,375 px | 8,936 px | 1,291 → 2,081 px |
| Capivara | 15,448 px | 11,855 px | 1,622 → 3,820 px |
| Baú | 5,082 px | 3,468 px | 0,884 → 2,698 px |

O mini reduz o erro médio reservado nos quatro objetos, mas perde fidelidade na vista fornecida. Existem regressões por ângulo; o baú também apresenta margem de orientação insuficiente. Nenhum caso passa pelo conjunto de critérios para prosseguir à validação com novas seeds. Contorno não comprova olhos, focinho ou detalhes internos corretos.

![Pescador: referência, TripoSR e Hunyuan mini](images/single-view-study/fisher-engines.webp)

Comparações completas: [gato](images/single-view-study/cat-engines.webp), [capivara](images/single-view-study/capy-engines.webp), [baú](images/single-view-study/chest-engines.webp).

A ablação de limpeza mantém o enquadramento da malha nativa. Removeu respectivamente 0/16/8/0 triângulos do TripoSR e 588/3.474/174/12 do mini. Nenhuma limpeza passou pelo critério de ganho reservado. Contagem de faces removidas não identifica se um fragmento era um componente legítimo.

## Transferência limitada de profundidade

Uma hipótese derivada utiliza o TripoSR como controle frontal e a amplitude de profundidade do mini como indicação de volume. A razão das amplitudes, ponderadas pela área da superfície, define o fator; os pixels reservados não escolhem esse fator. Foram testadas intensidades predefinidas de 25% e 50%, com deslocamento limitado a 5% da extensão do objeto e proteção da base.

Os vértices se deslocam ao longo dos raios da câmera frontal. Isso preserva sua projeção frontal, sem impor uma deformação arbitrária do eixo global. Nos oito candidatos, a silhueta frontal renderizada permaneceu idêntica ao controle; topologia e faixa inferior foram preservadas, sem novas faces colapsadas ou invertidas. Interseções da superfície não foram certificadas.

| Caso | Controle | Intensidade 50% | Decisão |
| --- | ---: | ---: | --- |
| Pescador | 6,904 px | 6,900 px | Ganho insuficiente |
| Gato | 15,375 px | 12,787 px | Redução de 16,8%, com regressão por vista |
| Capivara | 15,448 px | 15,293 px | Ganho insuficiente |
| Baú | 5,082 px | 4,737 px | Regressão por vista |

Nenhuma das oito variantes passou pelo critério combinado: ganho médio de pelo menos 5% e 0,2 px, sem perda de IoU maior que 0,005 ou aumento de contorno maior que 5% em qualquer vista reservada, além da integridade geométrica e preservação frontal. O método melhora uma propriedade de profundidade, mas não acrescenta detalhes ausentes na malha.

![Gato: referência, controle e duas intensidades de profundidade](images/single-view-study/cat-depth.webp)

Outros controles: [pescador](images/single-view-study/fisher-depth.webp), [capivara](images/single-view-study/capy-depth.webp), [baú](images/single-view-study/chest-depth.webp).

## Decisão e próxima hipótese

E01 passa a ter uma comparação controlada de arquiteturas concluída, sem substituição de motor. E02 possui um campo de profundidade que preserva a projeção frontal, mas ainda não uma correção robusta de forma. A produção conserva o caminho atual e a saída densa.

O próximo ensaio deve substituir o fator global por três faixas suaves de altura, ajustadas somente pelas silhuetas cardinais adicionais. As quatro oblíquas ficam reservadas. Isso testa se a restrição de profundidade global explica as regressões; não equivale a reconhecer semanticamente cabeça, carroceria e rodas. A aparência única no mestre continua pendente em E03. Um caso realmente novo permanece necessário antes de qualquer promoção.

## Reprodução e limites

- [Benchmark dos motores](../scripts/benchmark_single_view_engines.py), [ensaio de profundidade](../scripts/experiment_projective_depth.py) e [publicação das imagens](../scripts/publish_single_view_study.py).
- [Manifestos e medidas dos motores](experimentos/single-view-engines-2026-12-11.json), [medidas de profundidade](experimentos/single-view-depth-2026-12-11.json) e [hashes das imagens reais](images/single-view-study/sources.json).
- 309 testes Python e 32 JavaScript aprovados; verificação sintática JavaScript aprovada. Testes automatizados não substituem avaliação visual ou validação em Godot.
- Referências técnicas: [TripoSR](https://github.com/VAST-AI-Research/TripoSR) e [modelos Hunyuan3D-2](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/main/docs/source/modelzoo.md). Pesos e malhas completas permanecem fora do Git.


A hipótese de faixas foi executada posteriormente. O [estudo de profundidade por faixas](PROFUNDIDADE-POR-FAIXAS.md) apresenta a proteção geométrica, a sensibilidade e a ausência de ganho suficiente nos mestres multivista atuais.
