# ComfyUI-rx580 — RX 580 (Polaris / gfx803) funcional

Este diretório contém os ajustes que fazem o **[ComfyUI](https://github.com/Comfy-Org/ComfyUI)** funcionar com aceleração de GPU em placas **AMD RX 400/500 (Polaris, `gfx803`)**, especialmente a **RX 580 2048SP (8 GB)**, no Linux.

## Por que o ComfyUI oficial falha na RX 580

O ComfyUI Desktop / ROCm oficial instala **ROCm 7.14 + PyTorch 2.12**, que:

- só distribui kernels a partir de `gfx1010` (RDNA1 em diante), e
- o ROCR 7 rejeita o *legacy doorbell* do Polaris (`hsa_init failed with 1000`).

Resultado: `hipGetDeviceCount: Returned hipErrorNoDevice` → `RuntimeError: No CUDA GPUs are available`, mesmo com `sudo` e com o usuário nos grupos `render`/`video`. A placa não é defeituosa: simplesmente não é suportada oficialmente (ver [Comfy-Org/ComfyUI#14780](https://github.com/Comfy-Org/ComfyUI/issues/14780)).

## Solução

Usamos o rootfs turnkey da comunidade **[minpeter/rocm-gfx803](https://github.com/minpeter/rocm-gfx803)** (`pytorch2.15`: ROCm 10.1 patchado + PyTorch `2.15.0+gfx803` + `gfx803_ops`), sem Docker, executado via `unshare -m` + `chroot` (`sudo` apenas para montar o namespace isolado). O ComfyUI deste fork roda dentro desse rootfs usando o modelo de `lowvram`.

### O que este fork altera em relação ao upstream

| Arquivo | Ajuste |
| --- | --- |
| `main.py` | `dynamic_vram_supported()` retorna `False` para `gfx803` (evita o segfault do `comfy-aimdo` / DynamicVRAM no Polaris); além disso, `COMFYUI_RX580_CHUNKED_SDPA=1` habilita opcionalmente o SDPA chunked do `gfx803_ops` para resoluções maiores. |
| `rx580/install.sh` | Instalador em um comando: clona o runtime, baixa o rootfs (~17 GB), testa a GPU, cria o venv e instala o atalho no menu. |
| `rx580/setup-venv.sh` | Cria o venv reaproveitando o `torch 2.15.0+gfx803` do rootfs via `.pth` e instala os requisitos do ComfyUI sem sobrescrever o stack torch. |
| `rx580/start.sh` | Lançador que entra no rootfs e passa `--lowvram --disable-dynamic-vram`, reaproveitando `~/ComfyUI-Shared`. |
| `rx580/extra_model_paths.yaml` | Aponta modelos/input/output para `~/ComfyUI-Shared/`. |
| `rx580/ComfyUI-RX580.desktop` | Atalho “ComfyUI (RX 580 gfx803)” para o menu do sistema. |

Nenhum peso do ComfyUI official ou do ComfyUI Desktop é necessário. Todo o código do ComfyUI vem deste fork (upstream `Comfy-Org/ComfyUI`).

## Requisitos

- Linux com kernel que suporte `unshare --mount` e `/dev/kfd` + `/dev/dri/renderD128` (testado em CachyOS, kernel 7.4).
- AMD RX 470/480/570/580/590 (Polaris / `gfx803`, 4–8 GB VRAM).
- `git`, `python3`, `sudo`, ~45 GB livres em `$HOME` (17 GB download + ~25 GB rootfs extraído + venv).
- Usuário nos grupos `render` e `video` (o instalador cuida disso).

## Instalação

```bash
git clone https://github.com/berninidevlabs/ComfyUI-rx580.git
cd ComfyUI-rx580
./rx580/install.sh
```

O `install.sh`:
1. clona `https://github.com/minpeter/rocm-gfx803.git` em `~/rocm-gfx803`;
2. baixa o rootfs `ghcr.io/minpeter/rocm-gfx803:pytorch2.15` (~17 GB) para `~/rocm10/rootfs` via `rocm/oci_pull.py`;
3. valida `torch.cuda.get_device_name(0)` dentro do rootfs;
4. cria `venv/` neste fork com os `.pth` do runtime e instala `requirements.txt` (sem torch duplicado);
5. adiciona o usuário aos grupos `render`/`video` e cria o atalho **ComfyUI (RX 580 gfx803)**.

Se você acabou de ser adicionado aos grupos, faça logout/login (ou `newgrp render`) antes de iniciar.

## Uso

Pelo menu: **ComfyUI (RX 580 gfx803)**, ou no terminal:

```bash
./rx580/start.sh
```

A senha do `sudo` é pedida uma vez para montar o chroot. A interface abre em **http://127.0.0.1:8188**.

Variáveis opcionais:

| Variável | Padrão | Descrição |
| --- | --- | --- |
| `COMFYUI_RX580_PORT` | `8188` | Porta do servidor |
| `COMFYUI_RX580_HOST` | `127.0.0.1` | Endereço de escuta |
| `COMFYUI_RX580_SHARED` | `~/ComfyUI-Shared` | Pasta de modelos/input/output |
| `COMFYUI_RX580_VENV` | `<fork>/venv` | Local do ambiente virtual |
| `COMFYUI_RX580_RUNTIME_REPO` | `~/rocm-gfx803` | Local do clone de `minpeter/rocm-gfx803` |
| `ROCM10_ROOT` | `~/rocm10/rootfs` | Local do rootfs extraído |
| `COMFYUI_RX580_CHUNKED_SDPA` | `0` | `1` ativa SDPA chunked (útil em resoluções altas / pouca VRAM) |

Argumentos extras são repassados ao `main.py`, por exemplo `./rx580/start.sh --cpu` ou `--port 8190`.

## Modelo local (sem API externa)

O fork não versiona pesos de modelos (por tamanho), mas a instalação usa **um único checkpoint local**:
**Stable Diffusion 1.5 — `v1-5-pruned-emaonly.safetensors` (~4,0 GB)** em `~/ComfyUI-Shared/models/checkpoints/`.
Ele contém **U-Net + CLIP + VAE no mesmo arquivo**: carrega uma vez do disco e gera **100% local**, sem chave de API, sem internet e sem baixar nada na hora de gerar.

Workflow pronto para carregar na interface: [`rx580/workflows/sd15-local-rx580.json`](workflows/sd15-local-rx580.json)
(também copiado para `user/default/workflows/SD15 Local RX580.json` pelo instalador local).
No ComfyUI: **Workflows → SD15 Local RX580 → Run** (512×512, 20 passos, `dpmpp_2m`/`karras`, seed fixa 42).

**Teste offline verificado** (namespace de rede sem acesso externo + `HF_HUB_OFFLINE=1`):
`cuda:0 AMD Radeon RX 580 2048SP : native`, SD 1.5 512×512 em **32 s**, imagem coerente salva como
`sd15-rx580-local_00001_.png` em `~/ComfyUI-Shared/output/`.

Para continuar 100% offline, use apenas nós locais (`CheckpointLoaderSimple`, `CLIPTextEncode`,
`KSampler`, `VAEDecode`, `SaveImage`, LoRA/ControlNet salvos em `~/ComfyUI-Shared/models`) e
**evite os nós "API" / "Comfy API Nodes"**, que dependem de serviços externos e chave.

## Vídeo local (teste com a maçã, sem API externa)

Usando a imagem SD 1.5 já gerada, é possível testar o **pipeline nativo de vídeo do ComfyUI**
(`LoadImage → CreateVideo → SaveVideo`) sem baixar nenhum modelo ou depender de API:

1. Gere o loop animado local (PIL, 36 quadros @ 12 fps, 3 s, zoom/inclinação suave):
   ```bash
   python3 rx580/scripts/make_apple_loop.py
   ```
   Saída: `~/ComfyUI-Shared/input/apple_spin_loop.webp`.
2. No ComfyUI, carregue **`rx580/workflows/apple-video-local-rx580.json`**
   (ou **Workflows → Apple Video Local RX580**) e clique em **Run**.

**Resultado verificado:** `~/ComfyUI-Shared/output/apple-rx580-local_00001_.mp4`,
H.264, 512×512, 12 fps, 36 quadros, 3,0 s, gerado em ~2 s pela RX 580.

### Prompt refinado (mulher morena clara saindo da água)

Salvo em `rx580/workflows/woman-water-sd15-rx580.json` (**Workflows → Mulher na água (SD1.5)**):

```
photorealistic cinematic waist-up portrait of a beautiful adult woman with warm light tan olive skin and long straight dark wet hair, rising out of crystal clear turquoise water, tossing her hair backward, glossy straight hair strands whipped by motion, fine water droplets and delicate spray suspended in golden backlight, individual rivulets running down her shoulders, concentric ripples and caustics on the water surface, realistic fluid splash, shallow depth of field, 85mm lens, natural skin texture, pores, film grain
```

Negativo: `nude, topless, deformed, bad anatomy, extra limbs, distorted face, blurry, low quality, stiff hair, static, cartoon, CGI, watermark, text, plastic skin, oversaturated, fake droplets`

Para **partículas de água animadas** (gotas emitidas do arco cabelo/ombros com trajetória parabólica e
rastro de motion blur, névoa/spray e ondulações na superfície, em loop de 3 s), rode
`python3 rx580/scripts/water_particles.py [imagem-ou-animacao] [webp] [seed]` e depois carregue
`rx580/workflows/woman-water-particles-video-rx580.json`
(**Workflows → Mulher na água - Partículas RX580**). Saída verificada: H.264 512×512, 12 fps, 36 quadros.

### AnimateDiff (movimento real por IA)

O custom node `ComfyUI-AnimateDiff-Evolved` e o módulo `mm_sd_v15_v2.ckpt` (~1,8 GB, em
`~/ComfyUI-Shared/models/animatediff_models/`) estão instalados. Para reproduzir em outro clone:

```bash
git clone --depth 1 https://github.com/Kosinkadink/ComfyUI-AnimateDiff-Evolved.git custom_nodes/ComfyUI-AnimateDiff-Evolved
curl -L -o ~/ComfyUI-Shared/models/animatediff_models/mm_sd_v15_v2.ckpt \
  https://huggingface.co/guoyww/animatediff/resolve/main/mm_sd_v15_v2.ckpt
```

O workflow
`rx580/workflows/woman-water-animatediff-rx580.json`
(**Workflows → Mulher na água - AnimateDiff RX580**) anima a imagem base com SD 1.5 + AnimateDiff:
8 quadros, `dpmpp_2m/karras`, 12 passos, `denoise=0.45`, `context_length=8` — ~4 min na RX 580.
Depois rode `water_particles.py` sobre o MP4 convertido para WebP animado para somar as gotas e
ondulações, e exporte com `woman-water-final-rx580.json` (3 s, 36 quadros).

> Atenção (gfx803): o ROCclr do ROCm 10.1 patchado corrompe o contexto da GPU quando se executa
> AnimateDiff e outro prompt no **mesmo processo**. Rode o AnimateDiff com **uma única instância**
> do ComfyUI ativa e reinicie `./rx580/start.sh` depois de gerar o vídeo. Não rode duas instâncias
> simultaneamente na mesma RX 580 de 8 GB.

## Desempenho verificado (RX 580 2048SP, 8 GB)

- `cuda:0 AMD Radeon RX 580 2048SP : native`, `torch 2.15.0+gfx803`, `gfx803`.
- SD 1.5, 512×512, 15 passos, `--lowvram`: **~17 s** (~0,56 s/passo) após carregar o checkpoint.
- Saída coerente (imagem gerada na GPU, sem ruído).

Modelos grandes (SDXL/Flux) podem exigir `COMFYUI_RX580_CHUNKED_SDPA=1` e resoluções menores devido aos 8 GB de VRAM.

## Solução de problemas

- **`No CUDA GPUs are available` / `hsa_init failed with 1000`**: você está usando o ComfyUI Desktop/ROCm 7.x. Use este fork via `./rx580/start.sh`.
- **Permissão negada em `/dev/dri/renderD128`**: confirme `groups` contém `render` e `video`; relogue após `usermod`.
- **Segfault ao carregar checkpoint (`comfy_aimdo`)**: não passe `--enable-dynamic-vram`; o patch em `main.py` já desabilita DynamicVRAM para `gfx803`.
- **Abort após gerar (`Memobj map does not have ptr: 0x0` em `torch.cuda.empty_cache`)**: o patch em `comfy/model_management.py` já evita `empty_cache()` em `gfx803` (ROCclr do ROCm 10.1 patchado aborta ao liberar blocos; o alocador de cache do PyTorch reutiliza-os com segurança).
- **Erro de import circular `gfx803_ops.install_sdpa`**: não defina `GFX803_SDPA_AUTOLOAD=1` no ambiente; use `COMFYUI_RX580_CHUNKED_SDPA=1` (aplicado após o import do torch).

## Créditos e licenças

- **[Comfy-Org/ComfyUI](https://github.com/Comfy-Org/ComfyUI)** — projeto original, código-base e licença deste fork (ver `LICENSE` na raiz). Todo o crédito pelo motor ComfyUI pertence à Comfy Org e aos contribuidores do upstream.
- **[minpeter/rocm-gfx803](https://github.com/minpeter/rocm-gfx803)** — rootfs ROCm 10.1 + PyTorch 2.15 + patches `gfx803_ops`, `rocm-run`, `oci_pull.py` e imagens OCI que tornam o Polaris utilizável.
- **[Schaka/rocm-gfx803](https://github.com/Schaka/rocm-gfx803)** e demais projetos da comunidade ROCm `gfx803` (ROCm patchado, MIOpen/rocBLAS).
- [Comfy-Org/ComfyUI#14780](https://github.com/Comfy-Org/ComfyUI/issues/14780) — confirmação oficial da limitação do GCN 4 / RX 580.

Este fork é mantido por [berninidevlabs](https://github.com/berninidevlabs) para usuários reais de RX 580 e não é afiliado oficialmente à Comfy Org.

---

## English quickstart

```bash
git clone https://github.com/berninidevlabs/ComfyUI-rx580.git && cd ComfyUI-rx580
./rx580/install.sh      # pulls ROCm 10.1 + PyTorch 2.15 gfx803 rootfs and sets up the venv
./rx580/start.sh        # opens http://127.0.0.1:8188 on the RX 580
```

Upstream: [Comfy-Org/ComfyUI](https://github.com/Comfy-Org/ComfyUI). Runtime: [minpeter/rocm-gfx803](https://github.com/minpeter/rocm-gfx803).
