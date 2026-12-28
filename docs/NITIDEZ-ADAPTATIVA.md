# Nitidez adaptativa e proteção facial

O modo experimental usa as mesmas malhas, referências e observações da [projeção v1](PROJECAO-REGIONAL.md). A comparação isola o acabamento. Os mestres foram reutilizados sem repetir a geração neural. Os quatro exemplos também participaram do desenvolvimento, portanto não constituem validação em dados inéditos.

![Referência, projeção v1 e modo experimental](images/adaptive/compare.png)

## Nível principal

As colunas de cor e contornos representam médias das oito vistas. A coluna da cabeça mede o erro absoluto médio RGB no recorte frontal de maior confiança. Esses erros devem diminuir. Na coluna de contraste, 1 corresponde à intensidade média dos gradientes da referência.

| Modelo | Cor v1 → experimental | Cabeça | Contornos | Contraste |
|---|---:|---:|---:|---:|
| [Pescador](images/adaptive/fisher.jpg) | 31,32 → 30,93 | 57,71 → 56,64 | 0,4466 → 0,4540 | 1,138 → 1,071 |
| [Gato](images/adaptive/cat.jpg) | 51,15 → 51,22 | 37,23 → 36,93 | 0,2760 → 0,2769 | 0,966 → 0,963 |
| [Capivara](images/adaptive/capy.jpg) | 42,49 → 41,77 | 17,72 → 17,59 | 0,1953 → 0,1932 | 0,993 → 0,967 |
| [Baú](images/adaptive/chest.jpg) | 18,69 → 18,69 | Sem cabeça | 0,8610 → 0,8610 | 0,821 → 0,821 |

O pescador recuperou parte do contraste da referência, com perda na correspondência de contornos. No gato, a seleção escolheu uma alternativa de projeção pelas vistas principais nos três níveis. O ganho no recorte da cabeça coexistiu com uma pequena piora na média do modelo. A capivara melhorou a cor em todas as vistas do nível principal, com menor intensidade de detalhes. O baú preservou a textura.

## Critérios de seleção

- **Componentes.** A pintura aceita marcações de rodas quando as duas laterais exibem pares separados de tamanho e altura compatíveis. Essa verificação descartou os falsos positivos no baú e no pescador. Trata-se de uma regra geométrica sobre detecções já existentes. Objetos com uma roda visível podem ficar sem essa contribuição.
- **Rosto.** Os recortes de olhos e focinho têm prioridade sobre marcações sobrepostas. O erro de cor por região frontal pode subir até 0,25 e o erro de gradiente até 0,35 em relação à textura de entrada. Se todas as opções falharem, o sistema pode restaurar apenas os pontos vetados na textura e reavaliar as oito vistas. A transição usa três pixels protegidos e cinco de suavização.
- **Contraste.** Duas alternativas ajustam o reforço local conforme a diferença de gradientes entre a superfície e a referência alinhada. A seleção penaliza o afastamento do contraste médio em relação a 1. Os critérios usam a textura de entrada como base. A comparação independente com a v1 detectou perdas suficientes para manter a opção desligada por padrão.

## Níveis de detalhe e animação

O erro de cor no recorte da cabeça diminuiu nos nove níveis dos três personagens. Na capivara, a proteção localizada do olho reduziu o erro global do nível leve de 42,47 para 41,71 e o erro do recorte de 18,40 para 18,16. A primeira tentativa havia descartado toda a correção e atingido 44,17 de erro global. A versão final melhorou a cor nas 24 combinações de vista e nível da capivara.

A verificação dos GLBs confirmou a conservação de faces, posições e coordenadas UV. O Godot 4.7.1 validou o movimento e o alinhamento dos colisores nas [12 cenas dos quatro modelos](images/adaptive/godot.jpg). Os ensaios medem pintura e preservação das animações existentes. A forma das orelhas, do chapéu e dos bigodes ainda depende de refinamento geométrico.

## Reprodução

Com as referências, os mestres locais e os controles da auditoria e da projeção v1 disponíveis, executar no ambiente do projeto.

```powershell
python scripts/replay_paint.py --adaptive fisher cat capy chest
python scripts/report_projection.py --adaptive
python scripts/audit_motion.py --adaptive
$d = 'data/experiments/projection-v2/game'
Copy-Item scripts/check_component_scenes.gd "$d/check.gd"
godot_console --headless --path $d --editor --import --quit
godot_console --headless --path $d --script res://check.gd --quit-after 900
```
