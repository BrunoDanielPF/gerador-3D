# Reconhecimento semântico e reconstrução por partes

## Escopo da rodada

O experimento parte de um GLB texturizado com malha única, fechada, orientada em Y para cima e frente em +Z. O mestre e os níveis existentes permanecem intactos. A saída é um novo GLB com corpo fixo e nós rígidos independentes. O procedimento opcional trabalha sobre a superfície já reconstruída. Erros de pintura facial do mestre podem continuar visíveis.

![Original, partes isoladas e pose de teste](images/rigid-parts/comparison.jpg)

As imagens são renderizações locais dos GLBs. A importação e a movimentação no Godot 4.7.1 foram verificadas separadamente em modo sem interface.

## Método

1. Renderização de oito câmeras calibradas a 512 × 512. Grounding DINO Tiny fornece caixas e escores por vista. As detecções ficam vinculadas ao SHA-256 do arquivo.
2. Confirmação por forma e posição. Nos veículos, duas rodas em cada lateral permitem ajustar dois eixos simétricos. A largura interna é estimada. A tampa exige proporções de baú, evidência frontal e traseira e uma faixa escura horizontal. No personagem em pé, o contorno abaixo do rosto determina o plano do pescoço. A hipótese exige chapéu confirmado em pelo menos três vistas.
3. Cortes sólidos por cilindro ou plano com interpolação de UV. As faces novas usam uma amostra escura de baixa variação do próprio atlas. A dobradiça fica na borda traseira da seção. As peças são centralizadas nos respectivos pivôs e exportadas com transformações locais.
4. Reabertura do GLB e comparação em oito vistas. O ensaio exige IoU de silhueta de pelo menos 0,999 por vista, erro RGB médio absoluto até 0,005 na área comum, erro relativo de volume até 0,00001 e interseção amostrada com o corpo até 0,1% do volume móvel. Esses limites são experimentais.

## Resultados

| Entrada e caixas detectadas | Peças | Triângulos após corte | Maior erro RGB médio por vista (0–1) | Poses verificadas |
| --- | --- | ---: | ---: | ---: |
| [Gato](images/rigid-parts/cat-detections.json) | 4 rodas | 28.660 | 0,000759 | 96 |
| [Capivara](images/rigid-parts/capy-detections.json) | 4 rodas | 28.536 | 0,000674 | 96 |
| [Baú](images/rigid-parts/chest-detections.json) | Tampa | 26.344 | 0,000092 | 4 |
| [Pescador](images/rigid-parts/fisher-detections.json) | Cabeça e chapéu juntos | 24.510 | 0,001295 | 4 |
| [Lanterna](images/rigid-parts/lantern-detections.json) | Revisão | — | — | — |
| [Chaleira](images/rigid-parts/kettle-detections.json) | Revisão | — | — | — |

As quatro entradas separadas tinham 24.000 triângulos cada. O custo adicional foi de 2,1% a 19,4%. A silhueta em repouso coincidiu nas 32 renderizações. A referência dessas medidas é o GLB anterior ao corte. Os erros de ajuste das rodas foram 1,85 px no gato e 1,11 px na capivara. A lanterna recebeu falsos rótulos de baú, rejeitados pelo teste geométrico. A [chaleira](images/rigid-parts/kettle.json) passou pela ferramenta completa como controle adicional e ficou sem corte.

O [relatório](images/rigid-parts/results.json) registra pivôs, eixos, ângulos, interseções, erros por vista e nós verificados. As rodas giraram de 15° a 360° em passos de 15°, a tampa abriu até 45° e a cabeça girou entre −8° e +8°. O Godot verificou a orientação esperada, posição do pivô e imobilidade do corpo. O teste de interseção é geométrico e discreto. Não há garantia de colisão contínua, orçamento móvel ou estabilidade de animação esquelética. A tampa abre sobre uma superfície plana, sem cavidade interna. O fecho pode ser dividido pela linha de corte.

## Uso local

Com o ambiente de reconstrução, Grounding DINO e contexto OpenGL disponíveis, executar na raiz com uma pasta de saída nova.

```powershell
.venv\Scripts\python.exe -m app.prepare_parts modelo.glb saida-pecas
```

A pasta contém as vistas, detections.json e result.json. Apenas resultados aceitos produzem parts.glb. No Godot, importar o GLB e localizar os nós pelo nome. Para um script ligado à raiz do veículo, um teste de rotação local usa o eixo X.

```gdscript
extends Node3D

func _process(delta):
    for part in ["WheelFrontLeft", "WheelFrontRight", "WheelRearLeft", "WheelRearRight"]:
        var wheel := find_child(part, true, false) as Node3D
        if wheel:
            wheel.rotate_x(delta)
```

O eixo local de Lid é X, com abertura negativa. Head gira em Y. O arquivo não contém clipes, esqueleto ou colisores. A etapa é experimental e independente da interface web.

Para repetir o estudo com os dados locais de paired-levels-v1, executar em ordem scripts/study_rigid_parts.py, scripts/check_rigid_parts.py e scripts/verify_rigid_parts.py com a pasta rigid-parts-v2 livre. O último comando requer Godot no PATH. Os GLBs são artefatos locais. A rodada utilizou as detecções armazenadas da primeira passagem para comparar as revisões do corte sem repetir a inferência.
