# Indentação e compreensão de código

Projeto final de Métodos de Computação Experimental e Quantitativa (12576), PUC-Campinas, 2º semestre de 2026.

**Equipe:** Raphael Fernandes de Sellos Moreira (RA 19068386) e Caio Ribeiro Abrahao (RA 23006325)

## Pergunta e hipótese

Para leitores de código Java, o nível de indentação (0, 2, 4 ou 8 espaços) afeta o tempo médio necessário para determinar a saída de um trecho de código?

- H0: µ0 = µ2 = µ4 = µ8 (tempo médio de resposta igual nos quatro níveis)
- H1: pelo menos um µi difere dos demais (α = 0,05)
- VD principal: tempo de resposta (s), analisado em escala log. VD secundária: acerto (sim/não).
- Desenho: experimento com medidas repetidas; cada participante (bloco) resolve 4 tarefas, uma em cada nível, com ordem e trecho sorteados pelos autores originais.
- Teste previsto: ANOVA em blocos (participante como bloco) sobre o log do tempo. Alternativo: Friedman.

## Dados

- Fonte: pacote de replicação de Bauer, J.; Siegmund, J.; Peitek, N.; Hofmeister, J. C.; Apel, S. *Indentation: Simply a Matter of Style or Support for Program Comprehension?* ICPC 2019. Artigo: https://www.infosun.fim.uni-passau.de/publications/docs/Bauer19.pdf
- Repositório: https://github.com/brains-on-code/indentation (commit `b07a7c7e`, 11/03/2019)
- Arquivos usados: `Data and Analysis Scripts/22 Participants/Analysis/Results.csv` (uma linha por participante x tarefa) e `GeneralInfo.csv` (perfil). Usamos o conjunto de 22 participantes com ordem sorteada, o mesmo do artigo; os 17 extras com ordem fixa ficam de fora.
- Licença: **não declarada** no repositório original. Por isso os arquivos não são redistribuídos aqui: `baixar_dados.py` baixa sempre o mesmo commit e confere o SHA-256.
- Data de acesso: 02/11/2026.

## Como reexecutar

```
pip install -r requirements.txt
python baixar_dados.py      # cria dados/brutos/ e confere os checksums
python analise.py > resultados/saida_analise.txt   # limpeza + descritiva + teste
```

Sem acesso ao GitHub pela rede, clone o repositório original e rode `python baixar_dados.py --origem-local CAMINHO_DO_CLONE`.

## O que o script faz

**Limpeza** (`analise.py`, função `limpar`). Imprime quantas linhas sobram após cada passo:

1. remove tarefas com timeout;
2. remove tempo ou acerto ausente e tempo não positivo;
3. mantém só os níveis 0, 2, 4 e 8;
4. mantém só participantes com bloco completo (os 4 níveis, uma vez cada);
5. converte o tempo de ms para s, cria `log_tempo`, troca os UUIDs por P01 a P22 e traduz o perfil do alemão;
6. **sinaliza** (coluna `atipico`), mas não remove, tempos fora de 1,5 x IQR no log. A decisão de não remover foi tomada antes da análise.

Na versão atual nenhuma linha é removida (88 tarefas, 22 participantes) e 2 tempos são sinalizados.

**Descritiva** (função `descrever`). Gera, por nível de indentação, n, média, DP, mediana, quartis, mínimo, máximo, média geométrica e taxa de acerto. Gera a mesma tabela por posição da tarefa e por trecho de código, que são fatores de perturbação, e a tabela trecho x indentação.

**Teste** (função `testar`, saída em `resultados/teste_hipotese.txt`):

1. pressupostos: Shapiro-Wilk nos resíduos da ANOVA em blocos, Mauchly (esfericidade) e epsilon de Greenhouse-Geisser;
2. teste principal: ANOVA em blocos (participante = bloco) sobre `log_tempo`, com p corrigido por GG, eta² parcial e generalizado;
3. médias geométricas com IC 95% dentro de sujeitos (Cousineau-Morey), em `medias_ic95_por_indentacao.csv` e na figura de mesmo nome;
4. alternativo não paramétrico: Friedman, com W de Kendall;
5. comparações par a par exploratórias (t pareado no log, razão de tempos com IC 95%, d_z, correção de Holm) em `comparacoes_par_a_par.csv`;
6. sensibilidade: (a) controlando trecho e posição, (b) só respostas corretas, (c) sem os tempos atípicos;
7. VD secundária: acerto por Q de Cochran.

**Resultado:** F(3, 63) = 0,44, p = 0,725 (GG: p = 0,705), eta² parcial = 0,021; Friedman χ²(3) = 1,09, p = 0,779, W = 0,017; acerto Q(3) = 3,23, p = 0,357. Não se rejeita H0.

## Estrutura

```
baixar_dados.py   baixa os brutos (commit fixo + SHA-256)
analise.py        brutos -> dados limpos, tabelas e figuras
dados/brutos/     gerado por baixar_dados.py (não versionado)
dados/limpos/     tarefas.csv, participantes.csv (gerados)
resultados/       tabelas .csv, saida_analise.txt e teste_hipotese.txt
figuras/          tempo_por_indentacao.png, acerto_por_indentacao.png, medias_ic95_por_indentacao.png
```

## Dicionário de `dados/limpos/tarefas.csv`

| coluna | descrição |
|---|---|
| participante | P01 a P22 (anônimo) |
| posicao | ordem em que a tarefa apareceu (1 a 4) |
| trecho | programa Java mostrado (Do, Main, Program, Test) |
| indentacao | espaços por nível (0, 2, 4, 8) |
| tempo_s | tempo de resposta em segundos |
| log_tempo | ln(tempo_s) |
| acerto | 1 = saída correta, 0 = errada |
| dificuldade_rank | ordem de dificuldade percebida dada pelo participante (0 a 3) |
| atipico | tempo fora de 1,5 x IQR no log (só sinalizado) |
