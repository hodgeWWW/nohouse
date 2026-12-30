#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/Pawn.h"
#include "NoHouseMode.generated.h"

class FFront;
class FKeys;
class FPhotographer;
class UCameraComponent;

/** The player's eyes. */
UCLASS()
class ANoHousePawn : public APawn
{
	GENERATED_BODY()

public:
	ANoHousePawn();
	/** FOV from top to bottom, in degrees; ASPECT is width by height. */
	void Show(const FVector& Eye, const FRotator& Look, double Fov, double Aspect, float Exposure);
	/** FOCUS in centimetres. DRAMA, 0 to 1, draws the corners in and takes some colour out. */
	void Lens(double Focus, double Stop, double Drama);

private:
	UPROPERTY()
	TObjectPtr<UCameraComponent> Camera;
};

/** Starts the game. With -NoHouseShot=FOLDER it takes pictures of everything instead and closes. */
UCLASS()
class ANoHouseMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	ANoHouseMode();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	TSharedPtr<FFront> Front;
	TSharedPtr<FKeys> Keys;
	TSharedPtr<FPhotographer> Photographer;
};
