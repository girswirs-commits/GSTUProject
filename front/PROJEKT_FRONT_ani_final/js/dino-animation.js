// Переменная-переключатель (1 - динозавр, 0 - alert)
export let Block = 1; 

export function initDinoAnimation() {
    // 1. Создаем контейнер для динозавра (один раз при загрузке)
    let dinoContainer = document.getElementById('dino-container');
    if (!dinoContainer) {
        dinoContainer = document.createElement('div');
        dinoContainer.id = 'dino-container';
        
        const dinoImg = document.createElement('img');
        // ВАЖНО: Путь к вашей гифке
        dinoImg.src = 'image/animation/Dino.gif'; 
        dinoImg.alt = 'Динозавр';
        
        dinoContainer.appendChild(dinoImg);
        document.body.appendChild(dinoContainer);
    }

    // 2. Слушаем клик по кнопке "Подтвердить бронирование"
    document.addEventListener('click', (event) => {
        if (event.target && event.target.id === 'confirm-booking') {
            
            const bookingModal = document.getElementById('booking-modal');
            
            // ЛОГИКА ВЫБОРА
            if (Block === 0) {
                // Если Block = 0, просто показываем alert и закрываем окно
                alert('Успешно! Бронирование подтверждено.');
                bookingModal.close();
            } 
            else if (Block === 1) {

                document.body.classList.add('locked');
                // Если Block = 1, запускаем динозавра
                playDinoAnimation(bookingModal);
            }
        }
    });
}

function playDinoAnimation(modal) {
    const dino = document.getElementById('dino-container');
    if (!dino || !modal) return;

    // --- СБРОС ---
    dino.classList.add('reset-instant');
    dino.classList.remove('run-to-modal', 'run-away', 'face-left', 'run-from-right', 'run-back-right');
    dino.style.transform = '';
    dino.style.left = '';
    dino.style.transition = '';
    modal.classList.remove('pushed-out');
    
    modal.style.position = 'fixed';
    modal.style.top = '50%';
    modal.style.left = '50%';
    modal.style.margin = '0';
    modal.style.transform = 'translate(-50%, -50%)';
    modal.style.zIndex = '100';
    
    void dino.offsetWidth;
    dino.classList.remove('reset-instant');

    // --- СЦЕНА 1: УТАСКИВАЕМ ОКНО БРОНИРОВАНИЯ (как было) ---
    dino.classList.add('run-to-modal');

    setTimeout(() => {
        dino.classList.remove('run-to-modal');
        dino.classList.add('run-away');
        modal.classList.add('pushed-out');

        setTimeout(() => {
            modal.close();
            modal.style.position = '';
            modal.style.top = '';
            modal.style.left = '';
            modal.style.transform = '';
            modal.style.margin = '';
            modal.style.zIndex = '';
            modal.classList.remove('pushed-out');

                         // ==========================================
            // СЦЕНА 2: ОКНО ВЫЕЗЖАЕТ ПЕРВЫМ, ДИНОЗАВР ДОГОНЯЕТ
            // ==========================================
            
            // 1. Полный сброс динозавра
            dino.classList.add('reset-instant');
            dino.classList.remove('run-away', 'face-left', 'run-from-right', 'run-back-right');
            dino.style.transform = '';
            dino.style.left = '';
            dino.style.transition = 'none';
            
            setTimeout(() => {
                dino.classList.remove('reset-instant');
                
                const screenW = window.innerWidth;
                
                // 2. Телепортируем динозавра за правый край (он пока невидим, ждет своей очереди)
                dino.style.left = (screenW + 100) + 'px';
                dino.classList.add('face-left'); // Разворот влево
                
                // 3. Показываем окно блокировки за правым краем
                const banModal = document.getElementById('ban-modal');
                if (!banModal) return;
                
                banModal.style.display = 'block';
                banModal.style.transition = 'none';
                banModal.style.transform = `translate(${screenW + 100}px, -50%)`;
                
                setTimeout(() => {
                    // 4. ПЕРВЫМ выезжает окно блокировки из-за правого края в центр (2.5 секунды)
                    banModal.style.transition = 'transform 2.5s ease-out';
                    banModal.style.transform = 'translate(-50%, -50%)';
                    
                    // 5. Через 0.5 секунды после начала движения окна выбегает динозавр
                    setTimeout(() => {
                        dino.style.transition = 'left 1.5s ease-out';
                        dino.style.left = (screenW / 2 + 175) + 'px';
                        
                        setTimeout(() => {
                            // 6. Динозавр догнал окно (оба в центре). 
                            // Динозавр пробегает сквозь окно и уходит ВЛЕВО.
                            // Окно блокировки ОСТАЁТСЯ на месте.
                            
                            dino.style.transition = 'left 3s linear';
                            dino.style.left = (-screenW - 100) + 'px'; // Уходим за ЛЕВЫЙ край
                            
                            setTimeout(() => {
                                
                                
                                // Динозавр возвращается в исходную точку
                                dino.style.transition = 'none';
                                dino.style.left = '-750px';
                                dino.classList.remove('face-left');
                            }, 3000); // Время, за которое динозавр пробегает сквозь окно влево
                        }, 2000); // Время, за которое динозавр добегает до окна
                    }, 1000); // Динозавр выбегает через 0.5 сек после начала движения окна
                }, 50);
            }, 50);
        }, 3000);
    }, 2000);
}


        // ==========================================
    // ФИНАЛЬНЫЙ ДИНОЗАВР (вылезает снизу)
    // ==========================================
    let finalDino = document.getElementById('final-dino-container');
    if (!finalDino) {
        finalDino = document.createElement('div');
        finalDino.id = 'final-dino-container';
        
        const dinoImg = document.createElement('img');
        // ВАЖНО: Сначала ставим пустую картинку (прозрачный пиксель)
        dinoImg.src = 'image/animation/Dino_with_Button.png';
        // А настоящий путь храним в data-src
        dinoImg.setAttribute('data-src', 'image/animation/Dino_with_Button.gif'); 
        dinoImg.style.width = '100%';
        dinoImg.style.height = 'auto';
        dinoImg.style.display = 'block';
        
        finalDino.appendChild(dinoImg);
        document.body.appendChild(finalDino);
    }

        // Обработчик клика на кнопку "OK" в окне блокировки
    document.addEventListener('click', (event) => {
        if (event.target && event.target.id === 'ok-ban') {

            document.body.classList.remove('locked');
            // Скрываем окно блокировки
            const banModal = document.getElementById('ban-modal');
            const banOverlay = document.getElementById('ban-overlay');
            if (banModal) banModal.style.display = 'none';
            if (banOverlay) banOverlay.style.display = 'none';

            const finalDinoEl = document.getElementById('final-dino-container');
            const finalDinoImg = finalDinoEl ? finalDinoEl.querySelector('img') : null;

            if (finalDinoEl && finalDinoImg) {
                // 1. Показываем контейнер (он пока пустой, прозрачный)
                finalDinoEl.style.display = 'block';
                
                // 2. Через 50мс запускаем выезд
                setTimeout(() => {
                    finalDinoEl.classList.add('show-up');
                    
                    // 3. Слушаем момент, когда выезд закончится
                    const onDinoShown = (e) => {
                        if (e.propertyName !== 'bottom') return;
                        finalDinoEl.removeEventListener('transitionend', onDinoShown);
                        
                        // 4. ТЕПЕРЬ подставляем гифку, и она начинает играть с первого кадра
                        finalDinoImg.src = finalDinoImg.getAttribute('data-src');
                        
                        // 5. Ждем, пока гифка проиграет нажатие (например, 2.5 секунды)
                        setTimeout(() => {
                            // Динозавр уезжает вниз
                            finalDinoEl.classList.remove('show-up');
                            
                            // 6. Ждем, пока он скроется, и показываем черный экран
                            setTimeout(() => {
                                finalDinoEl.style.display = 'none';
                                const crashOverlay = document.getElementById('crash-overlay');
                                if (crashOverlay) crashOverlay.classList.add('show');
                            }, 1500); // Время выезда вниз
                            
                        }, 2500); // Время, пока гифка проигрывает нажатие
                    };
                    
                    // Вешаем слушатель на окончание выезда
                    finalDinoEl.addEventListener('transitionend', onDinoShown);
                    
                }, 50);
            }
        }
    });

    // Закрытие черного экрана
    document.addEventListener('click', (event) => {
        if (event.target && event.target.id === 'close-crash') {
            const crashOverlay = document.getElementById('crash-overlay');
            if (crashOverlay) crashOverlay.classList.remove('show');
        }
    });