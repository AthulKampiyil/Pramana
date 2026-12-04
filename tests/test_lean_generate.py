"""The lean no-cache loop gives the same tokens as plain greedy decoding (with repetition penalty), using a tiny
fake model with the backbone + lm_head layout AyurParam has. Skipped when torch is not installed (CI, laptops)."""
import pytest

torch = pytest.importorskip("torch")


class Body(torch.nn.Module):
    def __init__(self, v=11, h=8):
        super().__init__()
        torch.manual_seed(0)
        self.emb = torch.nn.Embedding(v, h)
        self.mix = torch.nn.Linear(h, h)

    def forward(self, input_ids=None, use_cache=False):
        x = self.emb(input_ids).cumsum(dim=1)          # depends on the whole prefix, like attention
        return (torch.tanh(self.mix(x)),)


class Fake(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.model, self.lm_head = Body(), torch.nn.Linear(8, 11, bias=False)


class Tok:
    eos_token_id, pad_token_id = 10, None


def reference(m, ids, n, penalty):
    for _ in range(n):
        logits = m.lm_head(m.model(input_ids=ids)[0]).float()[:, -1, :]   # full logits, then the last row
        for t in set(ids[0].tolist()):
            logits[0, t] = logits[0, t] * penalty if logits[0, t] < 0 else logits[0, t] / penalty
        nxt = logits.argmax(-1, keepdim=True)
        ids = torch.cat([ids, nxt], 1)
        if int(nxt) == Tok.eos_token_id:
            break
    return ids


def test_lean_loop_matches_reference():
    from pramana.llm import LocalLLM
    llm = LocalLLM.__new__(LocalLLM)                     # no weights: only the loop is under test
    llm.model, llm.tok, llm._torch = Fake(), Tok(), torch
    ids = torch.tensor([[1, 2, 3, 2]])
    with torch.no_grad():
        assert torch.equal(llm._greedy_no_cache(ids, 12, 1.1), reference(llm.model, ids, 12, 1.1))
