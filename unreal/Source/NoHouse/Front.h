#pragma once

#include "CoreMinimal.h"
#include "Game.h"
#include "Hud.h"
#include "RustCore.h"
#include "Stage.h"
#include "Voices.h"

class ANoHousePawn;
class SBox;
class SEditableTextBox;
class SOverlay;
class SVerticalBox;
class SWidget;
class UWorld;

/** The program as the player meets it: the menus, the rooms, the settings, and the match while there is one. */
class FFront
{
public:
	using FAct = TFunction<void()>;

	FFront(UWorld* World, ANoHousePawn* Pawn);
	~FFront();
	void Start();
	void Tick(double Dt);

	// Raw input, before anybody else sees it. True if it was meant for us.
	bool Key(const FKey& K, bool bDown, bool bRepeat);
	void Mouse(const FVector2D& By);
	bool Wheel(double Clicks, bool bShift);
	/** In your chair the mouse turns your head; menus get the pointer back. */
	bool Seated() const { return Game && !bPage && Game->Hud.bShow; }

	// Also used to take pictures of everything.
	void SetScene(int32 I);
	void Title();
	void Setup();
	void Friends(const FString& Problem = FString());
	void Settings(FAct Back);
	void OpenRoom(int32 Open);
	void Lobby(const FString& Problem = FString());
	void Practice(bool bDemo, int32 Foes);
	void LeaveRoom();
	void ClearPage();
	/** Looks from here instead of from where the player is. */
	TOptional<FStageView> Fixed;
	FStage Stage;
	int32 Scene = 0;
	/** Puts the match away and the regulars back at the table. */
	void Bring() { LeaveTable(); Extras(); }
	TUniquePtr<FGame> Game;

private:
	struct FLive { TSharedPtr<SBox> Box; TFunction<TSharedRef<SWidget>()> Fill; };
	struct FIdle;

	// Pieces of a page
	TSharedRef<SVerticalBox> Page(float Right = 0);
	TSharedRef<SWidget> Label(const FString& Text, float Size, const FLinearColor& Colour = Look::Cream, Look::EFace Face = Look::EFace::Plain, float Width = 0) const;
	TSharedRef<SWidget> Button(const FString& Text, FAct Act, float Size = 30, float Width = 0, bool bRed = false, TFunction<bool()> Chosen = {}, TFunction<bool()> Enabled = {}, const FString& Picture = FString(), FVector2D Cell = FVector2D::ZeroVector);
	TSharedRef<SEditableTextBox> Entry(const FString& Text, const FString& Hint, float Width, int32 Most, TFunction<void(const FString&)> Changed, FAct Done = {}, bool bSecret = false);
	void Add(const TSharedRef<SVerticalBox>& To, const TSharedRef<SWidget>& What, float Gap = 12) const;
	TSharedRef<SWidget> Row(const TArray<TSharedRef<SWidget>>& What, float Gap = 12) const;
	TSharedRef<SWidget> Head(const FString& Key) const;
	TSharedRef<SWidget> Choice(const FString& Name, int32 Count, TFunction<int32()> Now, TFunction<FString(int32)> Show, TFunction<void(int32)> Pick);
	TSharedRef<SWidget> Slide(const FString& Name, double From, double To, double Step, double Now, TFunction<FString(double)> Show, TFunction<void(double)> Done);
	TSharedRef<SWidget> Live(TFunction<TSharedRef<SWidget>()> Fill);
	/** Fills the parts that change by themselves again, or only one of them. */
	void Refresh(int32 Only = -1);
	TSharedRef<SWidget> Faces(FVector2D Cell);
	TSharedRef<SWidget> DeckChoice(FAct Changed);
	TSharedRef<SWidget> NameRow();
	TSharedRef<SWidget> SceneChoice(FAct Changed);
	TSharedRef<SWidget> RaiseChoice(FAct Changed);
	TSharedRef<SWidget> Seats(bool bMine);
	void LookForUpdate();
	void UpdateNews();
	/** Looks for a new version, fetches it and starts again. There is no way past it with an old one. */
	void Gate();

	void HostPage();
	void GuestPage();
	void Pause();
	void Ending(const FString& Text, const FString& Small, bool bCanWatch);
	/** Does THEN behind a drawn curtain, once everything for scene SCENE is there. */
	void Dark(FAct Then, int32 Scene = -1);

	void Tell(const FString& Op, NoHouseCore::FFields Fields = {}) const;
	bool Join(const FString& Code, TFunction<void(const FString&)> Home);
	void HangUp(bool bWait = false);
	void Doors();
	void Rules();
	NoHouseCore::FFields RuleFields() const;
	void RoomNews();
	void LobbyNews();
	void Enter(const FNews& Room);
	void Knock(const FString& Room, const FString& Password);
	void PlayOnline(FNews Begin, TArray<FNews> Rest);
	void Sit(const FSeating& Who);
	void LeaveTable();
	void Extras();

	FString MyName() const;
	FString RoomTitle() const;
	FString Face(const FNews& P) const;
	void Levels();
	void Quality();
	void FullScreen(bool bOn);

	TWeakObjectPtr<UWorld> World;
	TWeakObjectPtr<ANoHousePawn> Pawn;
	FVoices Sound;
	TUniquePtr<FIdle> Idle;

	TSharedPtr<SOverlay> Root;
	TSharedPtr<SBox> Paper;
	TSharedPtr<SHudView> HudView;
	TArray<FLive> Parts_;
	TArray<FAct> Todo;                 // what buttons asked for; done between frames
	bool bPage = false, bSeatedWas = true, bHosting = false, bGuest = false;
	float Curtain = 1, CurtainTo = 0;
	FAct Behind;                       // done once it is dark
	FString Awaited;                   // and this scene is loaded

	FString Who;
	int32 Foes = 3, Every = 8;
	bool bShort = false;
	double Time = 0, Sens = 0.4, Tried = -9;

	int64 Net = 0, Finder = 0, Updater = 0;
	FNews Company, Invite;             // who is in the room, and how to get in
	int32 Me = 0;
	int32 Boss = 0;                    // who can start the next match
	int32 Open = 0;                    // who can come in: 0 invited, 1 anyone, 2 password
	FString Pass, Listing = TEXT("off"), Note, NewVersion, UpdateState, UpdateWhy;
	int32 Percent = 0;
	double Loaded = 0, Moved = 0;      // megabytes, and when something last happened
	bool bGate = false, bLeaving = false;
	bool bCopied = false;
	TFunction<void(const FString&)> Home;
	TArray<FNews> Rooms;
	FString Search;
	TOptional<FNews> Asking;           // the room whose password is wanted
	FString Try;
};
