# Refinamento neural local

O estudo usa o nível principal dos [modelos por peças](ACABAMENTO-PECAS.md). A RTX 3050 de 6 GB executa o SAM e ajusta uma rede de deslocamento por objeto. A geração padrão permanece intacta.

## Controles sintéticos

![Coelho e urso em vista oblíqua](images/local-detail/synthetic.png)

O coelho e o urso são construídos por código. O controle inicial encurta as orelhas e reduz a profundidade do focinho. A malha alvo permite calcular o erro médio de posição dos vértices das peças faciais, em unidades do modelo. A sobreposição de máscaras mede interseção sobre união nas regiões visíveis de orelhas, focinho e nariz com mais de 50 pixels.

| Modelo | Sobreposição antes → depois | Erro 3D antes → depois | Redução do erro 3D |
|---|---:|---:|---:|
| Coelho | 63,1% → 76,0% | 0,03593 → 0,02238 | 37,7% |
| Urso | 65,4% → 82,8% | 0,02359 → 0,01810 | 23,3% |

As máscaras projetadas fornecem caixas ao SAM. A seleção exige confiança acima de 0,76 e sobreposição com a projeção acima de 0,48. O focinho frontal pode ser restringido à região escura central para excluir os olhos. A confiança do SAM é uma estimativa do modelo.

A rede aprende deslocamentos contínuos a partir das distâncias aos contornos nas quatro vistas principais. A seleção verifica as vistas principais e diagonais a 640 e 800 pixels, rejeitando aumentos de erro de silhueta ou cor em qualquer vista. Os controles sintéticos também usam a distância 3D como veto. As diagonais participam da seleção. Este teste mede recuperação de proporções conhecidas e não demonstra generalização para novas ilustrações nem geração de topologia ausente.

## Controles ilustrados e movimento

![Gato, capivara, pescador e baú](images/local-detail/motion.png)

Nenhuma das 80 propostas geométricas avaliadas nos três personagens ilustrados passou por todos os critérios. A geometria anterior foi preservada. A correção de pintura usa apenas amostras em que a máscara refinada concorda com a região projetada. Um fragmento de quatro triângulos da capivara passou a seguir o ornamento por contato exclusivo na superfície de corte. O baú foi copiado sem alteração.

| Personagem | Erro RGB anterior | Erro RGB atual |
|---|---:|---:|
| Gato | 52,43 | 51,63 |
| Capivara | 41,69 | 41,04 |
| Pescador | 39,76 | 39,32 |

A média usa oito câmeras a 800 pixels e sete instantes do clipe de dois segundos. A comparação usa a mesma pose em cada par e a região interna da referência estática. Por esse motivo, os números não são diretamente comparáveis aos do estudo em repouso. O erro de cor caiu em todos os 168 pares e o erro de silhueta permaneceu igual. A métrica não avalia a naturalidade do movimento nem colisões internas. O Godot verificou a importação dos seis arquivos e a rotação, estabilidade dos pivôs e retorno de 13 trilhas.

## Reprodução

Com os controles anteriores, o SAM em cache e CUDA disponível, executar no ambiente do projeto.

```powershell
python scripts/study_local_detail.py
python scripts/fit_local_detail.py
python scripts/validate_local_motion.py
python scripts/report_local_detail.py
$d = 'data/experiments/parts-finish-v1'
Copy-Item scripts/check_part_finish.gd $d
godot_console --headless --path $d --script res://check_part_finish.gd --quit-after 350 -- --detail
```

O pacote local em `data/experiments/local-detail-v1/results.zip` inclui os seis GLBs, as máscaras e as medições. Apenas o gato, a capivara e o pescador têm animação.
