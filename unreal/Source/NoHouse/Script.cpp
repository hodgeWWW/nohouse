#include "Script.h"

FScript* FScript::It = nullptr;

std::coroutine_handle<> FCo::FFinal::await_suspend(FHandle H) noexcept
{
	promise_type& P = H.promise();
	if (P.Next) return P.Next;
	if (P.bAlone)
	{
		// Its frame is still in use here, so it is cleared away a little later.
		FScript::It->Alone.RemoveSingleSwap(H);
		FScript::It->Gone.Add(H);
	}
	return std::noop_coroutine();
}

FCo::~FCo()
{
	if (!H) return;
	// Finished, or the one that waits for it is being cleared away.
	if (H.done() || bAwaited) { H.destroy(); return; }
	H.promise().bAlone = true;
	FScript::It->Alone.Add(H);
}

FScript::~FScript()
{
	Waiting.Empty();
	Tweens.Empty();
	const TArray<FCo::FHandle> Left = MoveTemp(Alone);
	for (const FCo::FHandle& H : Left) H.destroy();
	for (const FCo::FHandle& H : Gone) H.destroy();
	if (It == this) It = nullptr;
}

FTweenRef FScript::Tween(double Long, TFunction<void(double)> Step, double Delay)
{
	FTweenRef T = MakeShared<FTween>();
	T->Start = Time + Delay;
	T->Long = FMath::Max(Long, 1e-4);
	T->Step = MoveTemp(Step);
	Tweens.Add(T);
	return T;
}

void FScript::After(double Delay, TFunction<void()> Do)
{
	Tween(1e-4, [Do = MoveTemp(Do)](double K) { if (K >= 1) Do(); }, Delay);
}

void FScript::Tick(double Dt)
{
	Time += Dt;
	for (const FCo::FHandle& H : Gone) H.destroy();
	Gone.Reset();
	const TArray<FTweenRef> Now = Tweens;
	for (const FTweenRef& T : Now)
	{
		if (T->bDone || Time < T->Start) continue;
		const double K = FMath::Min(1.0, (Time - T->Start) / T->Long);
		T->Step(K);
		if (K >= 1) T->bDone = true;
	}
	Tweens.RemoveAll([](const FTweenRef& T) { return T->bDone; });

	// Whoever is woken may start to wait again, which is looked at next time.
	TArray<FWaiting> Old = MoveTemp(Waiting);
	Waiting.Reset();
	TArray<std::coroutine_handle<>> Wake;
	for (FWaiting& W : Old)
	{
		if (W.Ready()) Wake.Add(W.H);
		else Waiting.Add(MoveTemp(W));
	}
	for (const std::coroutine_handle<>& H : Wake) H.resume();
}
