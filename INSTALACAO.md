# Instalação — MediEvilDefinitiveHDPC 2.0

**Requires your own copy of the game; no game data included.**

Este repositório tem **só o código**. Nenhum arquivo do jogo é incluído nem pode ser distribuído junto.
Para jogar, **você precisa da sua própria cópia original do MediEvil de PlayStation**, copiada do seu disco.

---

## 1. O que você precisa

| Item | Para quê |
|---|---|
| Windows 10/11 64 bits e placa de vídeo com OpenGL 3.3 ou superior | rodar o jogo |
| [.NET 10 **Runtime**](https://dotnet.microsoft.com/download/dotnet/10.0) | rodar o `medievil.exe` |
| [.NET 10 **SDK**](https://dotnet.microsoft.com/download/dotnet/10.0) | só para **compilar** a partir do código |
| [Python 3](https://www.python.org/downloads/) | só para **gerar o disco em português** |
| **Sua cópia do MediEvil (USA)**, código **SCUS-94227**, em `.bin` + `.cue` (2 faixas) ou `.chd` | o jogo em si |

> Só a versão **americana (USA, SCUS-94227)** funciona. As versões europeias (PAL, ex. SCES-01492) e
> outras regiões dão erro `unsupported disc format` ou `file not found: SCUS_942.27`, porque o código do
> recomp foi convertido a partir do executável USA.

---

## 2. Onde colocar o jogo

Ao lado do `medievil.exe` deve existir uma pasta chamada **`game`** com a imagem do seu disco:

```
MediEvilDefinitiveHDPC\
├── medievil.exe
├── settings.json        (criado na primeira execução)
├── carda.sav / cardb.sav (cartões de memória, criados ao salvar)
└── game\
    ├── QualquerNome.cue
    ├── QualquerNome (Track 1).bin
    └── QualquerNome (Track 2).bin
```

- O nome do `.cue` **não importa**: o launcher usa automaticamente o primeiro `.cue` (ou `.chd`) da pasta `game`.
- A pasta pode ser movida ou copiada para outro PC: o caminho do disco é resolvido a partir da pasta do `medievil.exe`.
- O `.cue` precisa citar os nomes **exatos** dos `.bin` ao lado dele (linhas `FILE "..."`). Se você renomear um
  `.bin`, corrija também o `.cue`; senão aparece `Could not find file ... .bin`.

---

## 3. Jogo em português (opcional)

A dublagem e os textos em PT-BR vêm da tradução de fãs da **romsportugues** ("Medievil (Dublado Remake)"),
feita sobre a versão francesa. As ferramentas em `tools/ptbr` portam essa tradução para o seu disco USA,
gerando um disco híbrido (código USA + vídeos, falas e textos em português). Você precisa ter **as duas
imagens**: o seu MediEvil USA e a imagem da tradução.

```powershell
powershell -ExecutionPolicy Bypass -File tools\ptbr\build_all.ps1 `
  -UsaTrack1 "C:\Jogos\MediEvil (USA) (Track 1).bin" `
  -UsaTrack2 "C:\Jogos\MediEvil (USA) (Track 2).bin" `
  -PtBrBin   "C:\Jogos\Medievil (Dublado Remake) (www.romsportugues.com).bin" `
  -OutDir    "C:\Jogos\saida"
```

O resultado fica em `C:\Jogos\saida\gameptbr\` (com acentos) e `gameptbr_semacento\` (sem acentos, caso a fonte
mostre caracteres estranhos). Copie **o conteúdo** de uma dessas pastas para a pasta `game` do launcher.

---

## 4. Compilar a partir do código

1. Clone o repositório (o RecompOne já vem dentro dele):
   ```powershell
   git clone <url-deste-repositorio> MediEvilDefinitiveHDPC
   cd MediEvilDefinitiveHDPC
   ```
2. Coloque a **sua cópia USA** na pasta `disc\` com estes nomes exatos (o recompilador lê o código do jogo dela):
   ```
   disc\MediEvil (USA).cue
   disc\MediEvil (USA) (Track 1).bin
   disc\MediEvil (USA) (Track 2).bin
   ```
   O `.cue` precisa apontar para esses nomes de `.bin`.
3. Compile:
   ```powershell
   dotnet build RecompOne\RecompOne.sln -c Release
   dotnet run -c Release --project RecompOne\RecompOne.Recompiler config\MediEvil.json
   dotnet build RecompOne.MediEvil.csproj -c Release
   ```
4. O jogo compilado fica em `bin\Release\net10.0\`. Crie ali a pasta `game\` e coloque o disco
   (USA ou o PT-BR gerado no passo 3). Abra o `medievil.exe`.

---

## 5. Primeira execução e configurações

- Configurações → **Vídeo**: escala de renderização, taxa de quadros (até 240, interpolada) e latência da
  interpolação, VSync, tela cheia, filtragem de texturas, **texturas HD**, distância de desenho e dos objetos,
  campo de visão, vídeos em 16:9.
- Menu **Misc → Qualidade de Vida**: câmera livre no analógico direito, layout moderno de botões
  (X pula, Quadrado ataca), trapaças.
- Em tela cheia a barra de menu se esconde; mostre com o mouse no topo da tela ou **F1**.

### Texturas HD (opcional)

Copie um pacote de texturas do MediEvil feito para o DuckStation (arquivos `texpage-*.png`) para a pasta
**`replacements`** ao lado do `medievil.exe` (subpastas também funcionam). Ligue ou desligue em
Configurações → Vídeo → **Texturas HD**. O pacote é trabalho do respectivo autor e não vem neste repositório.

---

## 6. Problemas comuns

| Mensagem / sintoma | Causa e solução |
|---|---|
| `unsupported disc format` | Você abriu o `.bin` em vez do `.cue`, ou a imagem não é PS1 Mode2/2352. Use o `.cue`. |
| `Could not find file '...bin'` | O `.cue` cita um nome de `.bin` diferente do arquivo real. Corrija a linha `FILE "..."` do `.cue`. |
| `file not found: SCUS_942.27` | A imagem não é a versão USA. Use o MediEvil **USA (SCUS-94227)**. |
| O launcher pede o disco ao abrir | Não há nenhum `.cue`/`.chd` em `game\`, ou ele está quebrado. Confira a pasta. |
| Não abre / erro de .NET | Instale o **.NET 10 Runtime**. |
| Acentos aparecem como símbolos | Use o disco de `gameptbr_semacento`. |
| Leve engasgo com 240 fps | Vídeo → Latência da interpolação → **Suave**. |

---

## Aviso legal

Projeto pessoal baseado em [MediEvilRecomp](https://github.com/BlackLabelHQ/MediEvilRecomp) (BlackLabelHQ) e
[RecompOne](https://github.com/BlackLabelHQ/RecompOne) (licença MIT). MediEvil é propriedade da Sony Interactive
Entertainment. Use somente cópias do jogo que você possui; não compartilhe imagens de disco.
