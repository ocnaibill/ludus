# Ludus: mini compilador para máquinas de estados de jogos

Projeto final da disciplina **Bases da Engenharia de Software VII (Computação B)**.

Grupo: Bianco Da Costa Oliveira, Jhon Wilker e Gabriel Marcos.

Ludus é uma linguagem de domínio específico (DSL) para descrever o comportamento de
personagens e objetos de jogos como **máquinas de estados finitos**: estados, eventos,
transições com condição (guardas) e ações executadas ao entrar ou sair de um estado.

```
evento pular, pousar;

maquina Heroi inicial parado {
    estado parado  { ao pular => pulando; }
    estado pulando {
        entrada { energia = energia - 2.5; }
        ao pousar => parado;
    }
}

disparar Heroi.pular;
```

## Requisitos

* Python 3.8 ou mais recente. **Nenhuma biblioteca externa** é necessária.

## Como rodar o compilador

Todos os comandos são executados dentro da pasta `ludus`.

```bash
python3 ludus.py exemplos/demo_heroi.ludus
```

Mostra todas as fases para o mesmo código-fonte: tokens, árvore sintática, tabela de
símbolos, dobra de constantes, bytecode e a execução pelo interpretador.

```bash
python3 ludus.py exemplos/demo_heroi.ludus --vm
```

Executa pela máquina virtual (bytecode) em vez do interpretador.

```bash
python3 ludus.py exemplos/demo_heroi.ludus --pausa
```

Espera ENTER entre uma fase e outra (modo usado na apresentação).

```bash
python3 ludus.py exemplos/demo_heroi.ludus --fase lexico
```

Para na fase pedida: `lexico`, `sintatico`, `semantico`, `otimizacao`, `bytecode`,
`execucao` ou `tudo` (padrão).

```bash
python3 ludus.py exemplos/demo_heroi.ludus --vm --apenas execucao
```

Mostra só a fase pedida; as anteriores rodam em silêncio.

Outras opções: `--sem-otimizacao` desliga a dobra de constantes. Para tirar as cores,
use `NO_COLOR=1 python3 ludus.py ...`.

### Programas com erro para a demonstração

```bash
python3 ludus.py exemplos/erro_lexico.ludus
```

```bash
python3 ludus.py exemplos/erro_sintatico.ludus
```

```bash
python3 ludus.py exemplos/erro_semantico.ludus
```

## Modo interativo

```bash
python3 ludus.py exemplos/inimigo.ludus --interativo
```

Compila, executa o programa e, no fim, deixa as máquinas vivas esperando eventos
digitados no terminal. Com `--vm`, os eventos são executados pela máquina virtual.

| Comando | O que faz |
|---|---|
| `Guarda.jogadorPerto` | dispara o evento numa máquina (o mesmo que `disparar Guarda.jogadorPerto;`) |
| `tempo` | dispara o evento para todas as máquinas que o tratam |
| `estados` | estado atual de cada máquina |
| `valores` | valor das variáveis globais |
| `eventos` | eventos que cada máquina aceita no estado atual |
| `ajuda`, `sair` | lista de comandos e saída (Ctrl+D também sai) |

Máquina ou evento que não existem geram uma mensagem, e a sessão continua.

## Mini jogo no terminal

```bash
python3 jogo.py exemplos/arena.ludus
```

Um jogo de terminal em que **toda a lógica vem do programa Ludus**: o `jogo.py` não
sabe nada sobre heróis ou chefes. Ele compila o arquivo, liga cada evento de cada
máquina a uma tecla (`1`, `2`, `3`...) e mostra na tela os estados, as variáveis (com
barras) e as mensagens do programa. Se o programa declara o evento `tempo`, o jogo o
dispara sozinho a cada tique para as máquinas que o tratam, e o jogo termina quando uma
dessas máquinas chega a um estado `final`.

Na arena, o herói luta contra um chefe: `1` ataca, `2` defende e `3` descansa. Defender
enquanto o chefe ergue o machado reduz o dano de 25 para 5. Outras opções: `--vm`,
`--intervalo 2` (segundos por tique) e `--tique NOME` (outro evento como relógio).
Funciona também com `exemplos/inimigo.ludus`. Precisa de um terminal de verdade; no
Windows, instale antes o `windows-curses`.

## Exemplos

| Arquivo | O que mostra |
|---|---|
| `exemplos/demo_heroi.ludus` | o programa da apresentação, passando por todas as fases |
| `exemplos/inimigo.ludus` | IA de inimigo: patrulha, persegue, ataca e foge com pouca vida |
| `exemplos/porta.ludus` | duas máquinas (porta e chave) ligadas por uma variável, guardas e alarme |
| `exemplos/arena.ludus` | luta contra um chefe com fase furiosa, feita para o mini jogo |
| `exemplos/erro_*.ludus` | um programa com erro para cada fase |

## Como rodar os testes

```bash
python3 rodar_testes.py
```

Mostra um resumo: 6 programas válidos (a saída do interpretador, a da VM e a saída
esperada em `.saida` precisam ser iguais), 10 programas inválidos (cada um diz no
cabeçalho a fase e a quantidade de erros esperados) e os testes de unidade das fases.

O mesmo conjunto pode ser rodado com o unittest padrão:

```bash
python3 -m unittest -v testes.test_compilador
```

Os testes da sessão interativa, dos exemplos extras e do mini jogo ficam à parte:

```bash
python3 -m unittest -v testes.test_sessao
```

## Estrutura

| Arquivo | Papel |
|---|---|
| `ludus.py` | linha de comando; liga as fases e imprime a saída de cada uma |
| `gramatica.ebnf` | gramática completa em EBNF e expressões regulares dos tokens |
| `compilador/lexer.py` | **análise léxica** escrita à mão (autômato caractere a caractere) |
| `compilador/parser.py` | **análise sintática** descendente recursiva escrita à mão, com recuperação de erros |
| `compilador/arvore.py` | nós da AST e impressão da árvore |
| `compilador/semantica.py` | **análise semântica**: tabela de símbolos com escopos, tipos e regras do domínio |
| `compilador/otimizador.py` | dobra de constantes (bônus) |
| `compilador/interpretador.py` | execução percorrendo a AST |
| `compilador/bytecode.py` | geração de bytecode para uma VM de pilha (bônus) |
| `compilador/vm.py` | máquina virtual que executa o bytecode |
| `compilador/sessao.py` | sessão que mantém o programa vivo e recebe eventos de fora (modo interativo e jogo) |
| `jogo.py` | mini jogo de terminal (curses) movido por um programa Ludus |
| `compilador/erros.py` | formato das mensagens de erro (fase, linha, coluna e trecho do código) |
| `exemplos/` | programas de demonstração e um programa com erro para cada fase |
| `testes/validos`, `testes/invalidos` | programas de teste |

## Erros semânticos verificados

| Código | Erro |
|---|---|
| S01 | nome (variável ou máquina) não declarado |
| S02 | nome já declarado no mesmo escopo |
| S03 | tipos incompatíveis (atribuição, operador, condição, `repita`) |
| S04 | transição ou teste para estado que não existe |
| S05 | evento não declarado |
| S06 | estado inicial inexistente |
| S07 | divisão por zero com divisor constante |
| S08 | `disparar` dentro de `entrada`/`saida` (evita reações em cadeia) |
| S09 | estado `final` com transições |
| S10 | categoria errada (ex.: evento usado como valor) |
| S11 | estado repetido na mesma máquina |

Avisos (não impedem a execução): estado inalcançável, transição que nunca será usada,
estado sem saída que não foi marcado como `final`, evento disparado que a máquina não trata.