# Projeção regional de pintura

O ensaio reutiliza os mestres, os recortes verificados e as detecções da [auditoria anterior](AUDITORIA-PINTURA.md). A reexportação executa o acabamento da plataforma. Isso isola a pintura sem repetir a inferência neural. A calibração ajusta o deslocamento 2D de cada região visível por correspondência de contornos. As câmeras globais permanecem fixas.

![Recortes frontais das referências e das duas exportações](images/projection/compare.png)

## Comparação dos GLBs

Médias das oito vistas no nível principal. Os links mostram as vistas completas. Valores menores indicam menos erro de cor e menos contornos sem correspondência. O contraste é a razão de intensidade dos gradientes em relação à referência, cujo valor é 1.

| Modelo | Erro RGB anterior → atual | Contornos anterior → atual | Contraste anterior → atual | Escolha nos três níveis |
|---|---:|---:|---:|---|
| [Pescador](images/projection/fisher.jpg) | 33,761 → 31,323 | 0,4577 → 0,4466 | 1,054 → 1,138 | crisp |
| [Gato](images/projection/cat.jpg) | 53,347 → 51,155 | 0,2773 → 0,2760 | 0,931 → 0,966 | register |
| [Capivara](images/projection/capy.jpg) | 44,117 → 42,494 | 0,2010 → 0,1953 | 0,940 → 0,993 | register |
| [Baú](images/projection/chest.jpg) | 18,686 → 18,686 | 0,8610 → 0,8610 | 0,821 → 0,821 | original |

O erro de cor caiu em 72 das 96 combinações de vista e nível. As outras 24 mantiveram a textura do baú pixel a pixel. O detector confundiu detalhes do baú com rodas. O filtro rejeitou as alternativas nesse objeto. No pescador, o erro de cor também ficou abaixo do registro histórico de 33,088. Os contornos ficaram próximos do histórico de 0,4453 e o contraste superou a referência em 13,8%. Permanecem irregularidades no chapéu, nos bigodes do gato e nas orelhas da capivara.

## Seleção e limites

1. A passagem de profundidade identifica os pontos visíveis e suas coordenadas de textura. A correlação local usa recortes de componentes, incluindo olhos e focinho quando disponíveis.
2. Cinco alternativas variam o peso das vistas principais, a correção local e o reforço de detalhes. O ajuste fica limitado a 18 unidades por canal. As bordas das ilhas de textura recebem proteção.
3. Cada nível exige oito medições completas. A redução média do erro RGB deve superar 0,25, sem aumento médio do erro de contornos. O ganho médio de contraste deve ficar entre 0 e 0,10. Por vista, os aumentos máximos de erro são 0,05 em cor e 0,006 em contornos. A variação de contraste aceita vai de −0,01 a 0,14. A seleção minimiza o erro de cor somado a 110 vezes o erro de contornos.
4. A conferência reabre os GLBs a 640 px e mede recortes normalizados a 448 px. Os ângulos são os mesmos usados na seleção. Esta avaliação não mede generalização para pranchas inéditas. Houve uma mudança de 3 unidades na margem da capivara, a 1,96 pixel do corte UV e fora do alcance da interpolação bilinear.

As 12 malhas mantiveram faces, posições e coordenadas UV dentro das tolerâncias do teste. As texturas incorporadas coincidiram com os PNGs. O Godot 4.7.1 verificou o movimento dos componentes e o alinhamento dos colisores nas [cenas animadas](images/projection/godot.jpg).

## Reprodução local

Com os mestres e a auditoria de controle disponíveis em data/models e data/experiments, executar no ambiente Python do projeto.

```powershell
python scripts/replay_paint.py --regional fisher cat capy chest
python scripts/report_projection.py
python scripts/audit_motion.py --regional
$d = 'data/experiments/projection-v1/game'
Copy-Item scripts/check_component_scenes.gd "$d/check.gd"
godot_console --headless --path $d --editor --import --quit
godot_console --headless --path $d --script res://check.gd --quit-after 900
```
