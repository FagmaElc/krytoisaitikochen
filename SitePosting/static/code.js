function updatemenu() {
  if (document.getElementById('responsive-menu').checked == true) {
    document.getElementById('menu').style.borderBottomRightRadius = '0';
    document.getElementById('menu').style.borderBottomLeftRadius = '0';
  }else{
    document.getElementById('menu').style.borderRadius = '12px';
  }
}
function openLightbox(src) {
        const lightbox = document.getElementById('lightbox');
        const img = document.getElementById('lightbox-img');
        img.src = src;
        lightbox.style.display = 'flex';
    }

    function closeLightbox() {
        document.getElementById('lightbox').style.display = 'none';
    }

class Slider {
  constructor(sliderElement) {
    this.slider = sliderElement;
    this.slides = this.slider.querySelector('.slides');
    this.totalSlides = this.slides.children.length;
    this.currentIndex = 0;
    this.autoSlideInterval = null;

    // Кнопки управления внутри слайдера
    this.prevBtn = this.slider.querySelector('.prev');
    this.nextBtn = this.slider.querySelector('.next');

    this.prevBtn.addEventListener('click', () => this.moveSlide(-1));
    this.nextBtn.addEventListener('click', () => this.moveSlide(1));
    window.addEventListener('resize', () => this.updateSlide());

    this.startAutoSlide();
    this.updateSlide();
  }

  updateSlide() {
    this.slides.style.transform = `translateX(-${this.currentIndex * 100}%)`;
  }

  moveSlide(direction) {
    this.currentIndex = (this.currentIndex + direction + this.totalSlides) % this.totalSlides;
    this.updateSlide();
    this.resetAutoSlide();
  }

  startAutoSlide() {
    this.autoSlideInterval = setInterval(() => {
      this.moveSlide(1);
    }, 5000);
  }

  resetAutoSlide() {
    clearInterval(this.autoSlideInterval);
    this.startAutoSlide();
  }
}

// Инициализация всех слайдеров на странице
document.querySelectorAll('.slider').forEach(sliderEl => {
  new Slider(sliderEl);
});
