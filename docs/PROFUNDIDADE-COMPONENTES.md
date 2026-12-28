# Profundidade por componente em oito vistas

Quatro personagens sintéticos apresentaram redução de erro após o refinamento. Seis ilustrações conservaram os GLBs de entrada e o baú serviu como controle estático. O método permanece experimental e separado da geração no navegador.

## Personagens com geometria conhecida

A coruja e a foca foram construídas para este estudo. As oito imagens de cada personagem vêm de uma geometria de referência. A malha inicial apresenta alterações deliberadas nas proporções. O coelho e o urso partem dos resultados da etapa anterior.

| Modelo | Pixels divergentes por vista, antes → depois | Redução do erro de profundidade | Erro RGB antes → depois |
|---|---:|---:|---:|
| Coruja | 6.440 → 4.705 | 3,9% | 5,608 → 3,371 |
| Foca | 4.732 → 2.900 | 32,8% | 5,002 → 2,977 |
| Coelho | 2.235 → 1.022 | 9,8% | 2,594 → 1,014 |
| Urso | 622 → 441 | 9,3% | 0,972 → 0,916 |

![Coruja e foca](images/component-depth/fresh.png)
![Coelho e urso](images/component-depth/prior.png)

O mapa à direita representa a distância da superfície exportada à câmera. Vermelho indica proximidade e azul indica distância, com escala própria por imagem. A mudança de cor medida decorre do reposicionamento da superfície, sem repintura.

## Ilustrações e controles

Rádio, triciclo e robô são pranchas preexistentes adicionadas a esta avaliação. A calibração testa 16 ordens de câmera e ajusta o enquadramento para cada hipótese. Corrigir o sentido da órbita reduziu a divergência média do triciclo de 30.846 para 16.471 pixels. Essa diferença é de alinhamento da avaliação. As duas colunas usam a mesma câmera corrigida.

![Rádio, triciclo e robô](images/component-depth/drawings.png)

Sem peças rotuladas, os três objetos foram divididos em quatro regiões espaciais. Persistem falhas nas rodas do triciclo e nos braços do robô. No gato, na capivara e no pescador, as peças disponíveis também não produziram ganho que atendesse a todos os critérios. Os sete arquivos preservados foram conferidos byte a byte.

![Gato, capivara, pescador e baú](images/component-depth/controls.png)

## Método e limites

1. O renderizador identifica vértices visíveis por câmera. Ao longo de cada raio, 27 amostras procuram a entrada no volume compatível com as outras sete silhuetas. Esse limite aproxima a superfície externa e pode encobrir concavidades.
2. Uma rede por região aprende deslocamentos durante 100 passos na GPU. A malha mantém a topologia e as junções com regiões fixas. O ajuste livre falhou nos dois personagens novos. Restringir o deslocamento aprendido a uma escala por eixo permitiu corrigir os tufos da coruja e as nadadeiras da foca.
3. A seleção verifica silhueta e erro absoluto RGB na referência erodida em 384 e 640 pixels. Nenhuma vista pode piorar e cada grupo de quatro vistas, principais e diagonais, precisa reduzir a divergência total de silhueta. A tabela usa 640 pixels após reabrir os GLBs.
4. Nos sintéticos, a distância média absoluta à superfície de referência nos pixels comuns a 384 pixels também veta regressões por ângulo. Todas as vistas participam do ajuste e a geometria conhecida participa da seleção. Os resultados medem recuperação controlada. A profundidade real das ilustrações permanece desconhecida.

## Reprodução

Com o ambiente do projeto, PyTorch CUDA e renderização local, os dois novos controles podem ser gerados sem os arquivos privados dos demais estudos.

```powershell
.venv\Scripts\python.exe scripts/study_component_depth.py owl seal
.venv\Scripts\python.exe scripts/report_component_depth.py --fresh-only
```

Para a bateria completa, executar os dois comandos sem argumentos adicionais, com as referências em `data/models` e os GLBs anteriores em `data/experiments/local-detail-v1`. A saída em `data/experiments/component-depth-v1` inclui os GLBs, métricas por vista e o pacote local `models.zip`.
