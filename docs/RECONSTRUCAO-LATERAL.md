# Reconstrução lateral — escala física comum (experimental)

A entrada permanece a mesma prancha sintética 4×2. Nenhum GLB histórico, rótulo ou textura foi modificado. O teste produz apenas volumes brutos, sem pintura ou LODs, e mede a silhueta em 6 câmeras ortográficas de avaliação não usadas na inferência.

## O que mudou de verdade

O pré-processador do Hunyuan normaliza o lado maior individualmente. No triciclo, a frente media 216×227 px e a lateral esquerda 332×217 px na mesma prancha. Esticar cada vista até a mesma extensão efetiva aproximava indevidamente a largura frontal do comprimento lateral. O processador opcional em app/multiview_framing.py conserva uma escala compartilhada e centraliza sem alterar proporções. Usa a extensão do recorte original registrada na preparação e rejeita metadados incompatíveis. O comportamento padrão permanece inalterado.

## Sobreposição mediana / pior vista

| Triciclo | Silhueta |
| --- | --- |
| original | 73,66% / 69,98% |
| controle | 71,93% / 67,76% |
| carve_2p5 | 71,83% / 68,14% |
| carve_4p5 | 71,58% / 67,99% |
| slots | 70,66% / 66,68% |
| escala | 80,78% / 80,05% |

| Controles de regressão | Antes | Escala comum |
| --- | --- | --- |
| A_radio | 86,36% / 83,41% | 86,79% / 82,74% |
| C_robo | 86,90% / 84,46% | 85,23% / 83,05% |


A escala comum do triciclo aumentou a sobreposição mediana e a pior vista. Ainda não alcançou os 85% de mediana do piloto. O triciclo melhorou nos seis ângulos, mas há geometria extra visível perto do guidão. Importação do volume experimental no Godot verificada; isso não representa pacote texturizado ou pronto para animação.

O encaixe das câmeras laterais é um problema separado: as duas laterais encaixaram entre 80,8% e 83,2% com a orientação do template deste teste e perto de 47% com a orientação oposta. Isso não justifica trocar rótulos em outros modelos. Recortar usando as duas silhuetas melhorou o encaixe na prancha, mas não passou nas vistas reservadas. Deslocar vértices com a topologia fixa foi descartado pelo diagnóstico de normais. Inverter os slots laterais do Hunyuan também piorou a silhueta.

Esta é uma comparação de regressão, não validação geral. Testar novos objetos com pranchas consistentes antes de considerar qualquer promoção do perfil. As porcentagens de cor das cenas sem textura não fazem parte desta análise.

Artefatos locais: data/experiments/lateral-reconstruction-v1. Reproduzir com scripts/experiment_lateral_conditioning.py --variant shared-scale, scripts/experiment_lateral_silhouette.py e scripts/experiment_lateral_displacement.py.
