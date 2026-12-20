--!strict
-- Keeps a set number of slanted bars sliding right. One that has left the frame is replaced by a new random one.

local WIDTH, HEIGHT = 1920, 1080
local LEAN = 290 -- how far a bar leans over the frame's height
local TRAVEL = WIDTH + LEAN -- how far a bar's front edge goes before it reaches the far side

-- The ranges a new bar is drawn from: pixels, and pixels per second.
local MIN_WIDTH, MAX_WIDTH = 20, 180
local MIN_SPEED, MAX_SPEED = 30, 80
local EVEN = 1.6 -- how strongly the gaps are evened out; 0 = not at all, and the bars bunch up

-- front: the bar's front (right) edge, 0 as it enters. pace: the speed it was given. speed: its speed now.
type Bar = { front: number, width: number, pace: number, speed: number, path: Path }
type Bars = {
    onAir: Input<boolean>,
    count: Input<number>,
    color: Input<Color>,
    bars: { Bar },
    running: boolean,
    paint: Paint,
}

local function spawn(front: number): Bar
    local r = math.random()
    local width = MIN_WIDTH + (MAX_WIDTH - MIN_WIDTH) * r * r -- squared: more thin bars than wide ones
    local pace = MIN_SPEED + (MAX_SPEED - MIN_SPEED) * math.random()
    -- One path per bar, built once. draw() only moves it: a path mustn't change after it has been drawn.
    local path = Path.new()
    path:moveTo(Vector.xy(0, 0))
    path:lineTo(Vector.xy(width, 0))
    path:lineTo(Vector.xy(width - LEAN, HEIGHT))
    path:lineTo(Vector.xy(-LEAN, HEIGHT))
    path:close()
    return { front = front, width = width, pace = pace, speed = pace, path = path }
end

-- The first set is already spread over the frame: one bar near the middle of each equal slice.
local function firstSet(count: number): { Bar }
    local bars: { Bar } = {}
    local slice = TRAVEL / math.max(1, count)
    for i = 1, count do
        local bar = spawn(0)
        bar.front = (i - 0.75 + 0.5 * math.random()) * slice + bar.width / 2
        table.insert(bars, bar)
    end
    return bars
end

-- Each bar goes a little faster when the gap ahead of it is wider than the one behind, and slower when it is
-- narrower. The set is treated as a ring, so the first bar also keeps its distance from the last.
local function setSpeeds(bars: { Bar }, seconds: number)
    table.sort(bars, function(a: Bar, b: Bar): boolean
        return a.front > b.front
    end)
    local count = #bars
    local ring = TRAVEL + MAX_WIDTH
    local free = ring
    for _, bar in bars do
        free -= bar.width
    end
    local average = math.max(1, free / count)
    local ease = math.min(1, 0.5 * seconds) -- no jerks: a change takes about two seconds
    for i, bar in bars do
        local ahead = if i == 1 then bars[count].front - bars[count].width + ring else bars[i - 1].front - bars[i - 1].width
        local behind = if i == count then bars[1].front - ring else bars[i + 1].front
        local uneven = ((ahead - bar.front) - (bar.front - bar.width - behind)) / (2 * average)
        local speed = math.clamp(bar.pace * (1 + EVEN * uneven), 0.6 * MIN_SPEED, 1.3 * MAX_SPEED)
        bar.speed += (speed - bar.speed) * ease
    end
end

-- Off the right: swap the bar for a new one. It waits off screen on the left until there is room behind the last.
local function replaceGone(bars: { Bar })
    local room = 0.4 * ((TRAVEL + MAX_WIDTH) / #bars - MIN_WIDTH)
    for i, bar in bars do
        if bar.front - bar.width > TRAVEL then
            local front = 0
            for j, other in bars do
                if j ~= i then
                    front = math.min(front, other.front - other.width - room)
                end
            end
            bars[i] = spawn(front)
        end
    end
end

function advance(self: Bars, seconds: number): boolean
    if not self.onAir then
        self.running = false
        return false -- sleep; a change to an input (onAir) wakes the script again
    end
    if not self.running then -- a new take
        self.running = true
        self.bars = firstSet(self.count)
        return true
    end
    if #self.bars > 0 then
        setSpeeds(self.bars, seconds)
        for _, bar in self.bars do
            bar.front += bar.speed * seconds -- by time, not by frame, so the speed is the same at any frame rate
        end
        replaceGone(self.bars)
    end
    return true
end

function draw(self: Bars, renderer: Renderer)
    self.paint.color = self.color
    for _, bar in self.bars do
        renderer:save()
        renderer:transform(Mat2D.withTranslation(bar.front - bar.width, 0))
        renderer:drawPath(bar.path, self.paint)
        renderer:restore()
    end
end

return function(): Node<Bars>
    return {
        onAir = false,
        count = 8,
        color = Color.rgb(90, 90, 90),
        bars = {},
        running = false,
        paint = Paint.with({ style = 'fill', color = Color.rgb(90, 90, 90) }),
        advance = advance,
        draw = draw,
    }
end
