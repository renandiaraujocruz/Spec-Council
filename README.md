# spec-council

Mecanismo para **expandir e estressar especificações**: ideias, arquitetura de soluções, análise de sistemas,
investigação de código e diagnóstico de produção (thread dump, heap dump, métricas via Grafana MCP, telemetria de
banco via MCP). Você descreve o problema com o máximo de detalhes; um **conselho de papéis, cada um em um modelo
diferente**, levanta evidências, ataca pontos fracos, explora pontos fortes e oportunidades, debate só onde
discorda, e um **juiz independente** entrega um dossiê priorizado.

Prompts em inglês; tudo que é escrito para você sai em **português**.

## Instalação

A skill fica em `~/.agents/skills/spec-council` (formato aberto Agent Skills, lido pelo GitHub Copilot).
Primeiro clone o repositório nessa pasta:

| Sistema | Comando |
|---|---|
| Windows | `git clone https://github.com/renandiaraujocruz/Spec-Council "$env:USERPROFILE\.agents\skills\spec-council"` |
| Linux / macOS / WSL | `git clone https://github.com/renandiaraujocruz/Spec-Council ~/.agents/skills/spec-council` |

Para atualizar, rode `git pull` na mesma pasta e depois o instalador de novo.

Depois rode o instalador. Os instaladores são idempotentes:

| Sistema | Comando |
|---|---|
| Windows (PS 5.1 ou 7) | `powershell -ExecutionPolicy Bypass -File "$env:USERPROFILE\.agents\skills\spec-council\install.ps1"` |
| Linux / macOS / WSL / Git Bash | `bash ~/.agents/skills/spec-council/install.sh` |

O que fazem:
- ligam a skill em `~/.claude/skills/spec-council` (junction no Windows, symlink no Linux) para o Claude Code — fonte única;
- geram agentes opcionais `council-<papel>` a partir de `roles/*.md`:
  `~/.copilot/agents/council-<papel>.agent.md` e `~/.claude/agents/council-<papel>.md`
  (arquivos gerados têm um marcador; **edite `roles/*.md` e rode o instalador de novo**, não os gerados);
- avisam sobre CRLF em scripts bash/python e sobre ausência de Python.

Opções: `-NoAgents` / `--no-agents` (só a skill), `-Uninstall` / `--uninstall` (remove links e agentes gerados;
nunca apaga o conteúdo da skill nem arquivos sem o marcador).

Reinicie o Copilot / Claude Code depois de instalar.

## Uso

Peça em linguagem natural ou chame a skill pelo nome (`/spec-council` no Claude Code; no Copilot ela é carregada
pela descrição ou pedindo "use a skill spec-council"). Escreva o *brain dump* completo: contexto, objetivo,
restrições, o que já sabe, o que já tentou, fontes de evidência.

Exemplos:
- **Ideia**: "spec-council: quero um serviço de notificação multicanal para o portal X… (detalhes)".
- **Análise**: "spec-council, modo full: analise a arquitetura do módulo de faturamento neste repositório; preocupa-me
  acoplamento com o legado e o batch noturno…".
- **Diagnóstico**: "spec-council: desde o deploy de terça a API de consulta tem picos de p99 de 8 s. Tenho 3 thread
  dumps em `C:\dumps\td-*.txt`, um histograma em `histo-*.txt`, e o Grafana e o Postgres estão disponíveis via MCP;
  janela 14h–16h de ontem."
- **Retomar**: "spec-council resume 2026-12-03-notificacoes — os spikes do plano de validação deram estes resultados…".

### Fluxo
0. **Intake** — o facilitador monta o *Problem Brief* (`00-brief.md`), classifica o modo (`idea`, `analysis`,
   `diagnosis`) e a profundidade (`quick` padrão, `full` sob pedido ou alto risco), inventaria fontes (repositórios,
   dumps, MCPs disponíveis) e pergunta **só** lacunas críticas.
1. **Evidências** — pesquisador, investigador de código e investigador de runtime em paralelo → `01-evidence.md`
   com linha do tempo correlacionada (deploys ↔ métricas ↔ dumps ↔ código).
2. **Conselho, rodada cega** — advogado do diabo, explorador de oportunidades, arquiteto, negócio/usuário/operação,
   cada um com suas lentes (pre-mortem, STRIDE-lite, ISO 25010, SCAMPER, 5 porquês/Ishikawa…).
3. **Divergência** — se houver disputas relevantes, réplica cruzada com achados anonimizados (no máx. 2 rodadas).
4. **Síntese** — o juiz (modelo fora do painel) consolida, prioriza, registra dissensos e perguntas abertas →
   `03-synthesis.md` e, se útil, `04-validation-plan.md`.

Interação mista: roda sozinho, mas para quando uma lacuna crítica mudaria escopo/conclusões, quando você precisa
coletar um artefato, ou quando algo poderia afetar produção.

### Onde fica o dossiê
- Copilot: `<pasta da sessão>/files/council/<data>-<slug>/`.
- Claude Code (sem pasta de sessão): `~/.agents/council-runs/<data>-<slug>/`.
- Ou onde você pedir. Conteúdo: `00-brief.md`, `01-evidence.md`, `02-council/round-N/<papel>.md`,
  `03-synthesis.md`, `04-validation-plan.md`, `run.json` (modo, seed, modelo/tier por papel, rodadas).

## Rodízio de modelos

`models.json` define, por ferramenta, os modelos com **família** (fornecedor) e **tier** (`light`, `standard`,
`heavy`), e o tier/esforço exigido por papel. O sorteio (`scripts/pick_models.py` ou `pick_models.ps1`, mesmo
resultado para a mesma seed):
- sorteia **dentro do tier exigido** — papéis pesados (advogado do diabo, arquiteto, runtime, juiz) nunca recebem
  modelo leve; tarefas mecânicas (summarizer) nunca gastam modelo pesado; sem o tier, sobe para um mais forte e
  só desce com aviso;
- maximiza a diversidade de famílias no painel; o juiz recebe um modelo não usado pelo painel;
- registra a seed em `run.json` (reprodutível; "seed S", "modelo X para o juiz" e "sem rodízio" são aceitos).

> **Revise `models.json`**: a classificação de tiers é uma proposta inicial. Ajuste quando surgirem/saírem modelos.

Teste manual: `python3 scripts/pick_models.py --tool copilot --roles devils-advocate,architect,judge --available <ids> --seed 42`
(ou `powershell -File scripts\pick_models.ps1 -Tool copilot -Roles ... -Available ... -Seed 42`).

## Evidências de runtime
- **Thread dumps**: `scripts/thread_dump_summary.py td1.txt td2.txt td3.txt [--json]` — estados, pools, monitores
  disputados com dono, deadlocks, threads presas entre amostras, deltas de CPU. Ideal: 3 dumps com ~10 s de intervalo.
- **Heap**: `scripts/heap_dump_report.sh` / `.ps1` — sobre `.hprof` roda o Eclipse MAT headless (Leak Suspects,
  Overview, Top Components; precisa de Java 21+ para o MAT 1.17); sobre histogramas (`jcmd <pid> GC.class_histogram`)
  mostra classes que mais crescem. O `.hprof` nunca é lido diretamente pelos modelos.
- **Grafana / banco via MCP**: somente leitura, janelas delimitadas e comparação com baseline (RED/USE; queries
  lentas, locks, planos via `EXPLAIN` sem executar DML). Se um MCP não estiver acessível ao subagente, o facilitador
  consulta e salva em `RUN_DIR/evidence/`.
- Dumps e métricas podem conter dados pessoais: o dossiê registra só trechos necessários e mascarados (LGPD).

## Compatibilidade Copilot × Claude Code

| Recurso | GitHub Copilot | Claude Code |
|---|---|---|
| Descoberta da skill | `~/.agents/skills` (nativo) | `~/.claude/skills` (link criado pelo instalador) |
| Modelo por subagente | sim (`task` com `model`), vários fornecedores | sim, só aliases Claude (`opus`, `sonnet`, `haiku`, `fable`) |
| Esforço por chamada | sim (`reasoning_effort`) | **não**; usa `effort` no frontmatter de `council-<papel>` |
| Diversidade de fornecedores | completa | **limitada à família Claude** (ver extensão abaixo) |
| Agentes `council-<papel>` | `~/.copilot/agents/*.agent.md` | `~/.claude/agents/*.md` |
| Perguntas ao usuário | `ask_user` | `AskUserQuestion` |
| Pasta do dossiê padrão | pasta da sessão | `~/.agents/council-runs/` |
| MCPs nos subagentes | herdados da sessão | herdados da sessão |

**Extensão opcional (não implementada como dependência)**: no Claude Code, para diversidade de fornecedor, é possível
pedir que um papel seja executado por uma CLI externa instalada (por exemplo `codex exec` ou `gemini -p`) com o mesmo
prompt do §4 do `SKILL.md`, salvando a saída em `02-council/round-N/<papel>.md`.

O facilitador não tem agente gerado: ele é a sessão principal que executa a skill.

## Estrutura
```
SKILL.md              orquestração (fases, roster, sorteio, despacho, run.json)
models.json           pools/tiers/famílias e exigência por papel (editável)
roles/                _contract.md (regras comuns e formato de achado) + 10 papéis
lenses/               técnicas de análise (premortem, stride-lite, iso25010, scamper, thread-dump, heap-dump, …)
templates/            brief, evidence, finding, hypothesis, synthesis, validation-plan (em português)
scripts/              pick_models.{py,ps1}, thread_dump_summary.py, heap_dump_report.{sh,ps1}
install.ps1 / .sh     instalação/desinstalação
```

## Problemas comuns
- **`set: pipefail: invalid option` / `$'\r': command not found`**: arquivo `.sh`/`.py` com CRLF. O `.gitattributes`
  força LF; converta com `dos2unix` ou `git add --renormalize .`.
- **Acentos quebrados no PowerShell 5.1**: os `.ps1` precisam estar em UTF-8 **com BOM**.
- **Sem Python no Windows**: o sorteio usa `pick_models.ps1`; para `thread_dump_summary.py` instale Python 3 ou use
  `wsl python3` com caminhos convertidos por `wslpath`.
- **MAT não encontrado**: o `heap_dump_report` sai com código 3 e explica como instalar ou gerar um histograma.
- **Agentes não aparecem**: reinicie a ferramenta; confira se os arquivos `council-*` foram gerados.
