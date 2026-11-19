#include "raylib.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_ITEMS 8

typedef struct {
    char id[32];
    char path[256];
    char label[96];
    Texture2D tex;
} DemoItem;

static DemoItem items[MAX_ITEMS];
static int nitem;
static int selected;
static float orbit;

static void load_manifest(const char *manifest) {
    FILE *f = fopen(manifest, "r");
    if (!f) { fprintf(stderr, "cannot read manifest %s\n", manifest); exit(2); }
    char base[512];
    strncpy(base, manifest, sizeof base - 1);
    char *slash = strrchr(base, '/');
    char *bslash = strrchr(base, '\\');
    if (bslash && (!slash || bslash > slash)) slash = bslash;
    if (slash) *slash = 0; else strcpy(base, ".");
    char line[512];
    while (fgets(line, sizeof line, f)) {
        char id[32], path[256], label[96];
        if (sscanf(line, "item %31s %255s %95[^\n]", id, path, label) == 3) {
            if (nitem >= MAX_ITEMS) break;
            DemoItem *it = &items[nitem++];
            snprintf(it->id, sizeof it->id, "%s", id);
            snprintf(it->path, sizeof it->path, "%s/%s", base, path);
            snprintf(it->label, sizeof it->label, "%s", label);
            it->tex = LoadTexture(it->path);
            if (it->tex.id == 0) {
                fprintf(stderr, "cannot load %s\n", it->path);
                exit(2);
            }
            SetTextureFilter(it->tex, TEXTURE_FILTER_POINT);
        }
    }
    fclose(f);
    if (nitem == 0) { fprintf(stderr, "empty manifest\n"); exit(2); }
}

static void draw_gallery(Camera3D cam) {
    BeginMode3D(cam);
    for (int i = 0; i < nitem; i++) {
        float x = (float)(i % 4) * 2.15f - 3.225f;
        float y = (i / 4) ? 0.0f : 1.75f;
        float z = 0.0f;
        DrawCube((Vector3){x, y + 0.75f, z}, 1.52f, 1.52f, 1.52f, (Color){42, 48, 54, 255});
        DrawBillboard(cam, items[i].tex, (Vector3){x, y + 0.75f, z + 0.78f}, 1.45f, WHITE);
        DrawCubeWires((Vector3){x, y + 0.75f, z}, 1.54f, 1.54f, 1.54f, (Color){80, 95, 105, 180});
    }
    EndMode3D();
}

static void draw_ui(void) {
    DrawRectangle(0, 0, GetScreenWidth(), 54, (Color){12, 16, 20, 220});
    DrawText("GCS-12 functional surfaces - generated OpenKTG previews on simple geometry", 18, 12, 20, RAYWHITE);
    for (int i = 0; i < nitem; i++) {
        int x = 18 + (i % 4) * 310;
        int y = 64 + (i / 4) * 44;
        DrawText(TextFormat("%d %s", i + 1, items[i].label), x, y, 16,
                 i == selected ? (Color){120, 235, 160, 255} : (Color){190, 200, 205, 255});
    }
    DrawText("Keys 1-8 select; Left/Right orbit; F12 screenshot; Esc close", 18, GetScreenHeight() - 28, 16, (Color){155, 170, 178, 255});
}

int main(int argc, char **argv) {
    const char *manifest = "demo/functional-demo.glon";
    const char *shot = NULL;
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--manifest") && i + 1 < argc) manifest = argv[++i];
        else if (!strcmp(argv[i], "--shot") && i + 1 < argc) shot = argv[++i];
    }
    SetConfigFlags(FLAG_MSAA_4X_HINT);
    InitWindow(1280, 720, "GCS-12 functional surfaces");
    SetTargetFPS(60);
    load_manifest(manifest);
    Camera3D cam = {0};
    cam.position = (Vector3){0, 3.5f, 8.0f};
    cam.target = (Vector3){0, 1.7f, 0};
    cam.up = (Vector3){0, 1, 0};
    cam.fovy = 42;
    cam.projection = CAMERA_PERSPECTIVE;

    if (shot) {
        RenderTexture2D target = LoadRenderTexture(1280, 720);
        orbit = 0;
        BeginTextureMode(target);
        ClearBackground((Color){18, 22, 26, 255});
        draw_gallery(cam);
        draw_ui();
        EndTextureMode();
        Image grid = LoadImageFromTexture(target.texture);
        ImageFlipVertical(&grid);
        ExportImage(grid, TextFormat("%s/functional-demo-grid.png", shot));
        UnloadImage(grid);

        Camera3D close = {0};
        close.position = (Vector3){0.0f, 1.9f, 5.4f};
        close.target = (Vector3){0, 1.1f, 0};
        close.up = (Vector3){0, 1, 0};
        close.fovy = 42;
        close.projection = CAMERA_PERSPECTIVE;
        BeginTextureMode(target);
        ClearBackground((Color){18, 22, 26, 255});
        BeginMode3D(close);
        DrawCube((Vector3){0, 1.1f, 0}, 2.08f, 2.08f, 2.08f, (Color){42, 48, 54, 255});
        DrawBillboard(close, items[selected].tex, (Vector3){0, 1.1f, 1.06f}, 2.0f, WHITE);
        DrawCubeWires((Vector3){0, 1.1f, 0}, 2.10f, 2.10f, 2.10f, (Color){90, 105, 115, 200});
        EndMode3D();
        DrawText(items[selected].label, 28, 28, 30, RAYWHITE);
        DrawText("Close-up: functional texture on a simple cube", 28, 66, 18, (Color){170, 185, 192, 255});
        EndTextureMode();
        Image close_img = LoadImageFromTexture(target.texture);
        ImageFlipVertical(&close_img);
        ExportImage(close_img, TextFormat("%s/functional-demo-closeup.png", shot));
        UnloadImage(close_img);
        UnloadRenderTexture(target);
        CloseWindow();
        return 0;
    }

    while (!WindowShouldClose()) {
        if (IsKeyPressed(KEY_ONE)) selected = 0;
        if (IsKeyPressed(KEY_TWO)) selected = 1;
        if (IsKeyPressed(KEY_THREE)) selected = 2;
        if (IsKeyPressed(KEY_FOUR)) selected = 3;
        if (IsKeyPressed(KEY_FIVE)) selected = 4;
        if (IsKeyPressed(KEY_SIX)) selected = 5;
        if (IsKeyPressed(KEY_SEVEN)) selected = 6;
        if (IsKeyPressed(KEY_EIGHT)) selected = 7;
        if (IsKeyDown(KEY_LEFT)) orbit -= 1.5f;
        if (IsKeyDown(KEY_RIGHT)) orbit += 1.5f;
        if (IsKeyPressed(KEY_F12)) TakeScreenshot("functional-demo.png");
        BeginDrawing();
        ClearBackground((Color){18, 22, 26, 255});
        draw_gallery(cam);
        draw_ui();
        EndDrawing();
    }
    for (int i = 0; i < nitem; i++) UnloadTexture(items[i].tex);
    CloseWindow();
    return 0;
}
