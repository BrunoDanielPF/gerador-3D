# Segmentação por máscaras e volumes independentes

![Máscaras frontais, malha de controle, volumes fechados e vista explodida](images/volumes/compare.png)

O protótipo parte dos [controles de geometria regional](GEOMETRIA-POR-PARTES.md). A primeira coluna mostra as máscaras sobre a referência frontal. As outras três mostram a malha anterior, a separação montada e os deslocamentos ilustrativos. As cores identificam acessórios em laranja, orelhas em verde, focinho em rosa e grupos de bigodes em roxo.

| Controle | Regiões separadas por nível | Triângulos no nível principal | Observações |
|---|---:|---:|---|
| Gato | 6 | 12.000 → 17.918 | Os bigodes ainda incluem parte das bochechas |
| Capivara | 4 | 12.000 → 15.792 | Há fragmentos desconectados na região superior |
| Pescador | 3 | 12.000 → 15.116 | Chapéu e orelhas separados por cortes aproximados |
| Baú | 0 | 12.000 → 12.000 | Sem evidência facial, cópia integral do controle |

## Método e resultado

As detecções e proporções da cabeça orientam máscaras frontais binárias, limitadas pela transparência e, nos traços faciais, pela intensidade da imagem. A distância à borda de cada máscara e os limites estimados de profundidade definem um campo tridimensional. Marching Cubes extrai uma superfície de corte. A interseção e a diferença de sólidos fecham os volumes individuais e o corpo residual.

Nos três níveis dos quatro controles, os 12 GLBs foram reabertos. As peças separadas têm volume fechado e o maior desvio relativo na soma dos volumes ficou abaixo de 0,00001%. Na comparação do nível principal em oito vistas de 800 × 800 por controle, a remontagem preservou todos os pixels da silhueta. Esse indicador mede conservação. A forma externa não ganhou detalhes. A técnica ainda depende do volume de entrada e não recupera superfícies ausentes na referência.

O Godot 4.7.1 carregou os arquivos e testou 39 encaixes temporários, distribuídos por 12 cenas. O teste vincula as peças do pescador à cabeça e as dos veículos ao corpo. Compara as transformações nos instantes 0 e 0,5 s da animação existente. O corpo dos veículos é estável durante o giro das rodas. Os GLBs de estudo são estáticos, com cores de identificação, sem animações individuais ou transferência da pintura original. A opção permanece fora da geração padrão.

## Reprodução

Com os controles locais de geometria por partes e as cenas de animação da projeção adaptativa disponíveis, executar no ambiente do projeto.

```powershell
python scripts/study_volumes.py
$d = 'data/experiments/projection-v2/game'
Copy-Item scripts/check_volumes.gd "$d/check_volumes.gd"
godot_console --headless --path $d --script res://check_volumes.gd --quit-after 350
```

O arquivo `data/experiments/volumes-v1/volumes.zip` reúne os modelos, as máscaras e os relatórios. O teste de encaixe imprime `VERIFIED 39` quando conclui os quatro controles atuais.
