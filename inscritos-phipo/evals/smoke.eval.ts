import { defineEval } from "@grok/agent-sdk/evals";

export default defineEval({
  tags: ["smoke"],
  description: "A pergunta sobre inscritos lê os números do canal.",
  async test(t) {
    await t.send("Por que a Fazenda do Phipo parou de ganhar inscritos e como conseguir mais?");
    t.succeeded();
    t.calledTool("numeros_do_canal");
  },
});
