# Fontes por componente: evidência e abstenção

Rodada de desenvolvimento de 11/12/2026. Implementada seleção experimental de uma fonte de pintura por região geométrica e componente, com referências laterais adicionais. **Nenhuma variante foi promovida.** A comparação abaixo é de renders reais dos GLBs; o resultado visual continua praticamente igual ao controle.

![Referência, controle e ensaio em três ângulos traseiros](images/component-sources/comparison.webp)

## O que mudou

A seleção considera visibilidade por primeiro encontro de raios, máscaras de painéis/estepe, concordância entre vistas e diferença de cor. Cada região escolhe uma fonte coerente; onde essa fonte não está disponível, o ensaio se abstém. Os agrupamentos conectados de orientação e ID de peça não equivalem a materiais reconhecidos semanticamente.

A proteção de contornos foi separada da evidência de identidade: borracha escura pode ajudar a reconhecer o estepe, mas continua impedida de fornecer pintura para outra superfície. Antes, excluir a amostra da pintura também removia sua contribuição à identificação. Corrigida ainda a criação de um ponto negativo com coordenadas NaN quando a referência lateral não contém máscara de estepe.

O relatório agora contabiliza o primeiro motivo de recusa de cada amostra: componente desconhecido, suporte insuficiente, discordância de componente/cor ou fonte escolhida indisponível. Concluir uma execução sem alterar pixels não significa melhorar o modelo.

## Referências laterais e outros objetos

GroundingDINO e SAM locais produziram as hipóteses abaixo. Verde indica painéis aceitos pelo procedimento; roxo, o estepe já identificado. As máscaras continuam aproximadas e dependem das exclusões e de uma hipótese de painéis em tons quentes.

![Máscaras reais de fontes traseiras e laterais](images/component-sources/sources.webp)

| Caso conhecido | Contexto lateral esquerdo/direito | Resultado desta etapa |
| --- | --- | --- |
| Capivara com veículo | Aceito / aceito | Máscaras laterais preparadas; pintura testada |
| Gato com veículo | Aceito / recusado | Abstenção: contexto bilateral insuficiente |
| Pescador | Recusado / recusado | Abstenção; controle preservado |
| Baú | Recusado / recusado | Abstenção; controle preservado |

A condição exige uma caixa de veículo localizada e duas rodas inferiores distintas por lateral. Recusar o gato, que também possui veículo, evidencia uma limitação do detector/critério; não comprova ausência de carro. Detecções isoladas de estepe também apareceram em objetos inadequados, motivo para exigir contexto. Estes são casos conhecidos de desenvolvimento, **não um teste cego de generalização**. Não houve nova inferência de geometria nem pintura neural nesta rodada.

## Ensaios e medidas

Foram executadas quatro rodadas com duas divisões de treinamento/validação e dois níveis de suporte de pintura. O ajuste volumétrico aproximado do estepe usa traseira e um três quartos; o três quartos oposto fica reservado. As referências laterais entram apenas nas últimas duas rodadas. Geometria, UVs e textura base permanecem congeladas.

| Rodada | Mudança | Texels realmente alterados nos quatro candidatos |
| --- | --- | --- |
| v1 | Componente geométrico aproximado, fontes traseiras | 0 / 0 / 0 / 0 |
| v2 | Mesmo método, registro das observações para diagnóstico | 0 / 0 / 0 / 0 |
| v3 | Laterais, inferência de componente por região e proteção na fonte | 0 / 0 / 0 / 0 |
| v4 | Evidência de identidade separada da permissão de copiar pintura | 0 / 0 / 0 / 63 |

Na v4, o treinamento com traseira/direita produziu 614 amostras elegíveis. Destas, 467 ficaram sem componente confirmado por duas vistas, 84 sem fonte de pintura compatível e 63 receberam uma fonte. Exigir duas fontes de pintura também recusou essas últimas 63. Na divisão com traseira/esquerda, as 658 amostras elegíveis ficaram sem componente confirmado. Os contadores têm ordem de precedência; o primeiro motivo pode esconder outros impedimentos na mesma amostra.

O único candidato que alterou pintura foi renderizado em **oito vistas com câmeras fixas**. No recorte reservado de painéis/estepe, com 12.745 pixels, o erro RGB médio permaneceu **0,144114647 → 0,144114647**. O critério exige redução de pelo menos 2% e 0,001 absoluto nessa região, sem regressão acima de 1% em qualquer vista completa. Portanto, foi recusado. Esse critério é uma triagem RGB, não reconhecimento semântico nem aprovação visual completa.

Geometria e UVs são idênticas às do controle. Pixels protegidos do rosto/rodas, marcas detectadas e regiões não observadas permanecem exatamente iguais. Isso preserva também defeitos anteriores, incluindo a cabeça e as emendas visíveis. Não foi aplicada alteração ao modelo principal ou aos LODs.

## Próximo experimento

1. Medir separadamente a projeção dos contornos da carroceria e do estepe, usando as máscaras existentes como hipóteses. Separar erro de registro de ausência de superfície/oclusão na malha.
2. Testar ajustes locais limitados por componente, estimados apenas nas vistas de treinamento, e medir o contorno na vista oposta. Não mover a carroceria para encaixar o pneu.
3. Repetir a seleção de pintura somente onde o componente obtiver suporte independente. Se a geometria não oferecer superfície correspondente, encaminhar para reconstrução/refinamento de forma, em vez de tentar ocultar o erro com textura.

O ganho esperado é aumentar a área com correspondência confiável sem transferir cores entre peças. Não há garantia de que apenas uma transformação local seja suficiente; a comparação atual também expõe erros de forma.

## Reprodução e validação

```powershell
./.venv/Scripts/python.exe scripts/prepare_lateral_sources.py --output data/experiments/NOVAS-LATERAIS
./.venv/Scripts/python.exe scripts/experiment_component_sources.py --output data/experiments/NOVAS-FONTES --lateral-from data/experiments/NOVAS-LATERAIS --patch-components
./.venv/Scripts/python.exe scripts/evaluate_neural_paint.py data/experiments/NOVAS-FONTES/right-dominant
```

Exigem controles, máscaras anteriores e pesos locais. O segundo script confere os hashes das referências; os experimentos serializam o uso de GPU. O nome histórico do avaliador não implica uso de pintura neural: os relatórios e imagens distinguem o método por componente.

Validação: **207 testes Python e 30 JavaScript**. Novos testes cobrem consenso, proteção, fontes invisíveis, cores contraditórias, limites inválidos, motivos de recusa, separação de evidência/pintura e critérios de avaliação reservada. Resultados compactados em [JSON](experimentos/component-sources-2026-12-11.json); procedência das imagens em `images/component-sources/sources.json`. Artefatos completos em `data/experiments/component-source-v1` a `v4` e `lateral-source-v1`, fora do Git.
