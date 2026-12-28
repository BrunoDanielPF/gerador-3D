# Pintura de áreas sem observação

O estúdio privado mantém o GLB original como padrão. A opção **Ver pintura alternativa** aparece quando há uma segunda exportação com menor erro médio de cor no modelo principal. A opção altera a prévia, os níveis de detalhe, os clipes e o ZIP para Godot. O link **Voltar à original** restaura a primeira versão. A seleção vale para o projeto aberto.

Aplicável à geração multivista para jogos com três níveis e diagnósticos de cobertura, sem mapas de normais ou ciclo de qualidade da cabeça. A estimativa usa a profundidade das oito câmeras para buscar cores em regiões uniformes. A difusão na superfície reduz a influência de dobras e respeita as divisões identificadas entre peças. Só entram pixels de superfície marcados como ausentes que ainda contêm a cor de preenchimento. A margem externa das ilhas de textura também pode receber cor para evitar halos.

![Referências e renderizações dos modelos principal e alternativo](images/beta-difusao.png)

## Verificação de desenvolvimento

Nove exportações selecionadas após a geração inicial, com oito vistas por modelo. As referências são renderizações de objetos 3D. Os resultados das variantes ficam fora da pontuação da validação independente. A tabela apresenta o erro médio de cor do nível principal. Valores menores indicam maior proximidade com as referências nas regiões avaliadas.

| Modelo | Original | Alternativa |
|---|---:|---:|
| Humano de manga longa | 9,77 | 9,12 |
| Viatura | 28,85 | 28,10 |
| Automóvel | 26,37 | 26,12 |
| Alienígena | 11,73 | 7,82 |
| Morcego | 13,60 | 8,36 |
| Vaca | 48,40 | 43,34 |
| Cavalo | 11,43 | 9,82 |
| Cama | 14,33 | 10,76 |
| Estante | 10,69 | 10,23 |

Somente o alienígena passou pelo critério automático de seleção nos três níveis. A seleção considera cor, alinhamento de contornos e contraste por câmera e na média. Os demais pacotes têm aviso experimental. A medida média de desalinhamento dos contornos piorou nos dois veículos, na vaca e no cavalo no nível principal. A duplicação no rosto do morcego e a falta de profundidade da estante permanecem visíveis.

Nas 27 texturas, as transições fortes entre áreas observadas e lacunas caíram de 164.920 para 10.508. As 70.119 transições fortes entre pixels observados foram preservadas. A contagem considera vizinhos horizontais e verticais do mesmo triângulo com diferença de pelo menos 50 em algum canal RGB. Suavizar uma borda pode esconder um detalhe legítimo. A contagem isolada não comprova fidelidade visual.

O Godot carregou os três níveis dos nove modelos. A verificação da viatura e do humano cobriu 33 poses em cada um dos seis clipes. O script `scripts/check_fill.py` verifica cópias locais em `data/experiments/paint-packs/<caso>` com a alternativa em `paint/`. Compara os dados binários originais, os acessores do GLB, os arquivos no ZIP e os pixels de superfície fora das lacunas. As médias usam as medições registradas na exportação. [Dados por nível](experimentos/paint-fill.json).
