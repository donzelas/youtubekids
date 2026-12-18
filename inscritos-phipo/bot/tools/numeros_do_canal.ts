import { execFile } from "node:child_process";
import path from "node:path";
import { promisify } from "node:util";
import { fileURLToPath } from "node:url";
import { defineTool } from "@grok/agent-sdk/tools";
import * as z from "zod/v4";

const execFileAsync = promisify(execFile);
const aqui = path.dirname(fileURLToPath(import.meta.url));
const script = path.resolve(aqui, "../lib/ler_canal.py");
const python =
  process.env.PYTHON ||
  "C:\\Users\\Felipe Caus\\AppData\\Local\\Programs\\Python\\Python312\\python.exe";

type VideoRecente = {
  id: string;
  titulo: string;
  publicadoEm: string;
  url: string;
  visualizacoes?: number;
  curtidas?: number;
};

type NumerosDoCanal = {
  canal?: string;
  inscritos?: number | null;
  inscritosOcultos?: boolean;
  visualizacoesTotais?: number;
  videosNoCanal?: number;
  aviso?: string;
  videosRecentes?: VideoRecente[];
  erro?: string;
};

export default defineTool({
  description:
    "Lê o total de inscritos, as visualizações do canal e os 30 vídeos mais recentes da Fazenda do Phipo. Somente leitura. Não inventa histórico.",
  effect: "read",
  execution: "server",
  inputSchema: z.object({}),
  async execute() {
    try {
      const { stdout } = await execFileAsync(python, [script], {
        cwd: path.resolve(aqui, "../../.."),
        timeout: 120_000,
        maxBuffer: 2_000_000,
        windowsHide: true,
      });
      return JSON.parse(stdout) as NumerosDoCanal;
    } catch (erro) {
      const mensagem = erro instanceof Error ? erro.message : "Falha ao ler o canal.";
      return { erro: mensagem.slice(0, 500) };
    }
  },
});
