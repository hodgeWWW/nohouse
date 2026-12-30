#pragma once

#include "CoreMinimal.h"
#include <coroutine>

/**
 * Things that happen one after another at the table, written as if they were
 * a play: a function that returns FCo may co_await Wait(...), Until(...) or another FCo.
 *
 * It starts at once and runs until it first has to wait. Whoever does not wait
 * for it can simply drop what it returns; it goes on by itself.
 */
class FCo
{
public:
	struct promise_type;
	using FHandle = std::coroutine_handle<promise_type>;

	struct FFinal
	{
		bool await_ready() noexcept { return false; }
		std::coroutine_handle<> await_suspend(FHandle H) noexcept;
		void await_resume() noexcept {}
	};

	struct promise_type
	{
		std::coroutine_handle<> Next;     // who waits for this one
		bool bAlone = false;              // nobody holds it any more
		FCo get_return_object() { return FCo(FHandle::from_promise(*this)); }
		std::suspend_never initial_suspend() noexcept { return {}; }
		FFinal final_suspend() noexcept { return {}; }
		void return_void() {}
		void unhandled_exception() {}
	};

	explicit FCo(FHandle In) : H(In) {}
	FCo(FCo&& O) noexcept : H(O.H), bAwaited(O.bAwaited) { O.H = nullptr; }
	FCo(const FCo&) = delete;
	FCo& operator=(const FCo&) = delete;
	FCo& operator=(FCo&&) = delete;
	~FCo();

	bool await_ready() const { return !H || H.done(); }
	void await_suspend(std::coroutine_handle<> Who) { bAwaited = true; H.promise().Next = Who; }
	void await_resume() {}

private:
	FHandle H;
	bool bAwaited = false;
};

/** A value on its way from 0 to 1. */
struct FTween
{
	double Start = 0, Long = 0;
	TFunction<void(double)> Step;
	bool bDone = false;
	void Stop() { bDone = true; }
};
using FTweenRef = TSharedPtr<FTween>;

/** Runs all of this. There is one at a time, and it lives as long as the match does. */
class FScript
{
public:
	double Time = 0;
	static FScript& Now() { return *It; }

	FScript() { It = this; }
	~FScript();
	void Tick(double Dt);

	/** STEP is told every frame how far along it is, last of all 1. */
	FTweenRef Tween(double Long, TFunction<void(double)> Step, double Delay = 0);
	void After(double Delay, TFunction<void()> Do);

	struct FPause
	{
		TFunction<bool()> Ready;
		bool await_ready() const { return false; }
		void await_suspend(std::coroutine_handle<> H) { It->Waiting.Add({H, MoveTemp(Ready)}); }
		void await_resume() {}
	};
	static FPause Wait(double Seconds) { const double End = It->Time + Seconds; return {[End] { return It->Time >= End; }}; }
	static FPause Until(TFunction<bool()> Ready) { return {MoveTemp(Ready)}; }
	static FPause Until(FTweenRef T) { return {[T] { return !T || T->bDone; }}; }

private:
	friend class FCo;
	struct FWaiting { std::coroutine_handle<> H; TFunction<bool()> Ready; };
	static FScript* It;
	TArray<FWaiting> Waiting;
	TArray<FTweenRef> Tweens;
	TArray<FCo::FHandle> Alone, Gone;
};
