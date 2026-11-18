#include "raylib.h"

int main(void)
{
    InitWindow(1280, 720, "GCS8 raylib Android baseline");
    SetTargetFPS(60);
    while (!WindowShouldClose())
    {
        BeginDrawing();
        ClearBackground((Color){10, 18, 24, 255});
        DrawText("raylib Android baseline", 60, 80, 36, (Color){220, 235, 240, 255});
        DrawText("OpenGL ES context / touch ready", 60, 130, 24, (Color){120, 200, 180, 255});
        DrawCircle(160, 260, 48, (Color){220, 90, 60, 255});
        DrawText("Tap/back closes", 60, 340, 22, (Color){200, 210, 220, 255});
        EndDrawing();
    }
    CloseWindow();
    return 0;
}
